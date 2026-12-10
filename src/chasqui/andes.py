"""Map a local Chasqui check to ANDES v1 evidence and verify it offline."""

import argparse
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from chasqui import __version__, contracts, verify

ANDES_REVISION = "097bd91905cb92b0e7033fba9067bc9e4d3653b3"
ANDES_VERSION = "1.0.0"
RECORD_LIMIT = 4 * 1024 * 1024
METHOD = "chasqui-verify exact findings v0.1"
PRODUCER = {"id": "chasqui-verify", "type": "tool"}


def _encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "utf-8"
    )


def _read(path, limit=RECORD_LIMIT):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise contracts.DelegationError(
            "record_too_large", "A supplied record exceeds its byte limit."
        )
    return raw


def input_identity(evidence, criteria):
    inputs = {
        "chasqui-criteria": contracts.sha256_hex(criteria),
        "chasqui-evidence": contracts.sha256_hex(evidence),
    }
    inventory = [
        {"path": key, "sha256": digest} for key, digest in sorted(inputs.items())
    ]
    return {
        "inputs": inputs,
        "source": {
            "kind": "snapshot",
            "snapshot_sha256": contracts.sha256_hex(_encode(inventory)),
        },
    }


def _outputs(report):
    return [
        {
            "id": "chasqui-report",
            "type": "artifact",
            "sha256": contracts.sha256_hex(report),
        }
    ]


def _observation(contract, contract_digest, check_id, evidence, criteria):
    identity = input_identity(evidence, criteria)
    if contract["kind"] != "task_contract" or any(
        contract[key] != value for key, value in identity.items()
    ):
        raise contracts.DelegationError(
            "task_identity_mismatch",
            "The frozen task does not bind these evidence and criteria bytes.",
        )
    matches = [
        criterion["id"]
        for criterion in contract["criteria"]
        for check in criterion["checks"]
        if check["id"] == check_id
        and check["purpose"] == "check"
        and check["evidence_type"] == "measurement"
    ]
    if len(matches) != 1:
        raise contracts.DelegationError(
            "unsupported_check",
            "Select a frozen check with purpose check and evidence type measurement.",
        )
    report = verify.verify(evidence, criteria, identity["inputs"]["chasqui-evidence"])
    outcome = "succeeded" if report["outcome"] == "pass" else "failed"
    bound = {
        "schema_version": ANDES_VERSION,
        "project_id": contract["project_id"],
        "task_id": contract["task_id"],
        "contract_sha256": contract_digest,
        "attempt_id": f"verify-{uuid.uuid4().hex}",
        "outcome": outcome,
        **identity,
    }
    tools = {"chasqui": __version__, "python": platform.python_version()}
    environment = _encode(
        {
            "platform": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "tools": tools,
            "andes_revision": ANDES_REVISION,
            "verifier_sha256": contracts.sha256_hex(Path(verify.__file__).read_bytes()),
            "contracts_sha256": contracts.sha256_hex(
                Path(contracts.__file__).read_bytes()
            ),
        }
    )
    attempt = _encode({**bound, "kind": "attempt", "owner": contract["owner"]})
    report_bytes = _encode(report)
    receipt = _encode(
        {
            **bound,
            "kind": "evidence_receipt",
            "attempt_sha256": contracts.sha256_hex(attempt),
            "check_id": check_id,
            "criteria": matches,
            "evidence_type": "measurement",
            "purpose": "check",
            "producer": PRODUCER,
            "observed_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "method": METHOD,
            "environment": {
                "sha256": contracts.sha256_hex(environment),
                "tools": tools,
            },
            "outputs": _outputs(report_bytes),
            "limitations": [
                "Exact matching applies only to the selected fixture findings."
            ],
        }
    )
    return {
        "attempt.json": attempt,
        "receipt.json": receipt,
        "report.json": report_bytes,
        "environment.json": environment,
    }


def _verified_bundle(path):
    attempt = _read(path / "attempt.json")
    receipt = _read(path / "receipt.json")
    report = _read(path / "report.json")
    environment = _read(path / "environment.json")
    record = contracts.json_object(receipt)
    env = record.get("environment")
    if (
        record.get("attempt_sha256") != contracts.sha256_hex(attempt)
        or record.get("outputs") != _outputs(report)
        or not isinstance(env, dict)
        or env.get("sha256") != contracts.sha256_hex(environment)
    ):
        raise contracts.DelegationError(
            "artifact_digest_mismatch",
            "The measurement bundle no longer matches its receipt.",
        )
    review = contracts.json_object(report)
    expected_outcome = {"pass": "succeeded", "fail": "failed"}.get(
        review.get("outcome")
    )
    if (
        expected_outcome is None
        or record.get("kind") != "evidence_receipt"
        or record.get("evidence_type") != "measurement"
        or record.get("producer") != PRODUCER
        or record.get("method") != METHOD
        or record.get("outcome") != expected_outcome
        or contracts.json_object(attempt).get("outcome") != expected_outcome
        or record.get("inputs")
        != {
            "chasqui-evidence": review.get("evidence_sha256"),
            "chasqui-criteria": review.get("criteria_sha256"),
        }
    ):
        raise contracts.DelegationError(
            "invalid_measurement",
            "The bundle does not describe the recorded Chasqui check.",
        )
    return [attempt, receipt]


def _run_upstream(root, python, records, *, context=None, observatory=None):
    with tempfile.TemporaryDirectory(dir=root) as directory:
        scratch = Path(directory)
        command = [str(python), "-E", "-B"]
        mode = "structure" if context is None else "current"
        if observatory is None:
            command.extend([str(root / "scripts/validate_task_evidence.py"), mode])
        else:
            command.extend(
                ["-m", "observatory", "--archive", str(observatory), "import", "a31"]
            )
        if context is not None:
            context_path = scratch / "context.json"
            context_path.write_bytes(context)
            command.extend(["--context", str(context_path)])
        for index, raw in enumerate(records):
            path = scratch / f"record-{index}.json"
            path.write_bytes(raw)
            command.append(str(path))
        try:
            run = subprocess.run(
                command, cwd=root, capture_output=True, timeout=30, check=False
            )
            if observatory is not None and run.returncode == 1:
                refusal = contracts.json_object(run.stderr).get("error")
                if isinstance(refusal, str) and refusal:
                    raise contracts.DelegationError("observatory_refused", refusal)
            result = contracts.json_object(run.stdout)
            if observatory is not None:
                if run.returncode != 0 or type(result.get("admitted")) is not int:
                    raise ValueError("Unexpected Observatory status")
                return result
            accepted = "valid" if context is None else "verified"
            rejected = "invalid" if context is None else "blocked"
            if result.get("mode") != mode or (
                run.returncode,
                result.get("status"),
            ) not in {(0, accepted), (1, rejected)}:
                raise ValueError("Unexpected validator status")
        except (
            OSError,
            ValueError,
            TypeError,
            RecursionError,
            subprocess.TimeoutExpired,
        ) as error:
            raise contracts.DelegationError(
                "andes_unavailable",
                "The pinned ANDES validator did not return a valid result.",
            ) from error
    return result


@contextmanager
def _validator(checkout, python):
    with tempfile.TemporaryDirectory(prefix="chasqui-andes-validator-") as directory:
        root = Path(directory)
        archive = root / "upstream.tar"
        try:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(checkout.absolute()),
                    "archive",
                    f"--output={archive}",
                    ANDES_REVISION,
                    "scripts",
                    "schemas",
                    "observatory",
                ],
                env=os.environ
                | {
                    "GIT_NO_LAZY_FETCH": "1",
                    "GIT_ALLOW_PROTOCOL": "",
                    "GIT_NO_REPLACE_OBJECTS": "1",
                },
                capture_output=True,
                check=True,
                timeout=15,
            )
            with tarfile.open(archive) as snapshot:
                snapshot.extractall(root, filter="data")
        except (OSError, subprocess.SubprocessError, tarfile.TarError) as error:
            raise contracts.DelegationError(
                "andes_unavailable",
                "The pinned ANDES source is unavailable in the supplied checkout.",
            ) from error

        def validate(records, *, context=None, observatory=None):
            return _run_upstream(
                root,
                python.absolute(),
                records,
                context=context,
                observatory=observatory,
            )

        yield validate


def _observe(options, evidence, criteria, validate):
    raw_contract = _read(options.contract)
    contract_digest = contracts.sha256_hex(raw_contract)
    if contract_digest != options.contract_sha256:
        raise contracts.DelegationError(
            "contract_digest_mismatch", "The task contract did not match its pin."
        )
    if validate([raw_contract])["status"] != "valid":
        raise contracts.DelegationError(
            "invalid_andes_record", "ANDES rejected the frozen task contract."
        )
    bundle = _observation(
        contracts.json_object(raw_contract),
        contract_digest,
        options.check_id,
        evidence,
        criteria,
    )
    if validate([bundle["attempt.json"], bundle["receipt.json"]])["status"] != "valid":
        raise contracts.DelegationError(
            "invalid_andes_record", "ANDES rejected the generated records."
        )
    path = Path(
        tempfile.mkdtemp(
            prefix="chasqui-observation-", dir=options.output_parent.absolute()
        )
    )
    try:
        for name, raw in bundle.items():
            (path / name).write_bytes(raw)
    except OSError:
        shutil.rmtree(path, ignore_errors=True)
        raise
    return {
        "bundle": str(path),
        "sha256": {name: contracts.sha256_hex(raw) for name, raw in bundle.items()},
        "outcome": contracts.json_object(bundle["receipt.json"])["outcome"],
    }


def _verify_selection(validate, records, context, *, observatory=None, approval=None):
    selection = contracts.sha256_hex(
        _encode(
            {
                "context_sha256": contracts.sha256_hex(context),
                "records_sha256": sorted(contracts.sha256_hex(raw) for raw in records),
            }
        )
    )
    if observatory is not None and approval != selection:
        raise contracts.DelegationError(
            "import_selection_mismatch",
            "The approved import pin does not match the selected records.",
        )
    result = validate(records, context=context)
    result["selection_sha256"] = selection
    if observatory is not None and result["status"] == "verified":
        result["observatory"] = validate(
            records, context=context, observatory=observatory.absolute()
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    identify = commands.add_parser(
        "identity", help="Fingerprint the existing evidence and criteria."
    )
    observe = commands.add_parser(
        "observe", help="Replay a check and write a private ANDES observation."
    )
    current = commands.add_parser(
        "verify", help="Apply the upstream current validator with a separate context."
    )
    for command in (identify, observe):
        command.add_argument("--evidence", required=True, type=Path)
        command.add_argument("--criteria", required=True, type=Path)
    for command in (observe, current):
        command.add_argument(
            "--andes",
            required=True,
            type=Path,
            help="Local checkout with the pinned ANDES commit.",
        )
        command.add_argument(
            "--andes-python",
            required=True,
            type=Path,
            help="Local Python with ANDES dependencies installed.",
        )
        command.add_argument("--contract", required=True, type=Path)
    observe.add_argument("--contract-sha256", required=True)
    observe.add_argument("--check-id", required=True)
    observe.add_argument("--output-parent", required=True, type=Path)
    current.add_argument(
        "--context",
        required=True,
        type=Path,
        help="Independent operator-owned validation context.",
    )
    current.add_argument("--bundle", required=True, type=Path)
    current.add_argument(
        "--record",
        action="append",
        type=Path,
        default=[],
        help="Additional ANDES record, such as a handoff.",
    )
    current.add_argument(
        "--import-observatory", type=Path, help="Existing operator-selected archive."
    )
    current.add_argument(
        "--approve-selection", help="Exact selection_sha256 from a successful verify."
    )
    options = parser.parse_args()
    if options.command == "verify" and bool(options.import_observatory) != bool(
        options.approve_selection
    ):
        parser.error(
            "An Observatory import requires both --import-observatory and --approve-selection."
        )

    try:
        if options.command in {"identity", "observe"}:
            evidence = _read(options.evidence, verify.DOCUMENT_LIMIT)
            criteria = _read(options.criteria, verify.DOCUMENT_LIMIT)
        if options.command == "identity":
            print(json.dumps(input_identity(evidence, criteria), sort_keys=True))
            return 0
        with _validator(options.andes, options.andes_python) as validate:
            if options.command == "observe":
                result = _observe(options, evidence, criteria, validate)
            else:
                records = [_read(options.contract), *_verified_bundle(options.bundle)]
                records.extend(_read(path) for path in options.record)
                result = _verify_selection(
                    validate,
                    records,
                    _read(options.context),
                    observatory=options.import_observatory,
                    approval=options.approve_selection,
                )
        print(json.dumps({"andes_revision": ANDES_REVISION, **result}, sort_keys=True))
        return 1 if result.get("status") == "blocked" else 0
    except contracts.DelegationError as error:
        print(json.dumps({"code": error.code, "message": str(error)}))
    except (OSError, TypeError, ValueError, RecursionError):
        print(
            json.dumps(
                {
                    "code": "invalid_input",
                    "message": "Could not read or write the supplied artifacts.",
                }
            )
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
