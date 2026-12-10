"""Evaluate an exact, paired trial roster against protected fixture findings."""

import argparse
import json
import re
from pathlib import Path
from statistics import median

from chasqui import contracts, verify

VARIANTS = ("baseline", "candidate")
CASE_ID = re.compile(r"[a-z][a-z0-9-]{0,31}")
VERSION = "0.1"
MAX_CASES = 16
MAX_REPETITIONS = 10
RUNTIME_ERRORS = {
    "backend_error",
    "invalid_request",
    "invalid_response",
    "locality_unverified",
    "mcp_protocol_error",
    "model_identity_mismatch",
    "model_unavailable",
    "timeout",
    "unavailable",
    "unsupported_backend",
}


def _is_pin(value):
    return (
        isinstance(value, str) and contracts.SHA256_PATTERN.fullmatch(value) is not None
    )


def _read(root, relative, pin, kind):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise contracts.DelegationError(
            "invalid_artifact_path",
            "An evaluation input is outside the experiment directory.",
        )
    with path.open("rb") as stream:
        raw = stream.read(verify.DOCUMENT_LIMIT + 1)
    if len(raw) > verify.DOCUMENT_LIMIT:
        raise contracts.DelegationError(
            "artifact_too_large", f"The {kind} exceeds its input limit."
        )
    if contracts.sha256_hex(raw) != pin:
        raise contracts.DelegationError(
            f"{kind}_digest_mismatch", f"The {kind} bytes do not match their pin."
        )
    return raw


def _protocol(raw):
    body = contracts.json_object(raw)
    fields = {"schema_version", "cases", "models", "repetitions", "environment_sha256"}
    cases, models, repeats = (
        body.get("cases"),
        body.get("models"),
        body.get("repetitions"),
    )
    if (
        body.keys() != fields
        or body["schema_version"] != VERSION
        or not _is_pin(body["environment_sha256"])
        or not isinstance(cases, dict)
        or not 1 <= len(cases) <= MAX_CASES
        or any(
            not CASE_ID.fullmatch(key) or not _is_pin(value)
            for key, value in cases.items()
        )
        or not isinstance(models, dict)
        or models.keys() != set(VARIANTS)
        or not all(_is_pin(pin) for pin in models.values())
        or type(repeats) is not int
        or not 1 <= repeats <= MAX_REPETITIONS
    ):
        raise contracts.DelegationError(
            "invalid_protocol",
            "Specify pinned cases, two pinned models, an environment, and a bounded repetition count.",
        )
    return body


def _pairs(protocol):
    ordinal = 0
    for case in sorted(protocol["cases"]):
        for repeat in range(1, protocol["repetitions"] + 1):
            order = VARIANTS if ordinal % 2 == 0 else VARIANTS[::-1]
            yield case, repeat, order
            ordinal += 1


def _trials(raw, protocol, protocol_pin):
    body = contracts.json_object(raw)
    trials = body.get("trials")
    expected = [
        (case, repeat, variant)
        for case, repeat, order in _pairs(protocol)
        for variant in order
    ]
    error = contracts.DelegationError(
        "trial_roster_mismatch",
        "Submissions must cover every frozen pair in alternating order, including failures.",
    )
    if (
        body.keys() != {"schema_version", "protocol_sha256", "trials"}
        or body["schema_version"] != VERSION
        or body["protocol_sha256"] != protocol_pin
        or not isinstance(trials, list)
        or len(trials) != len(expected)
    ):
        raise error
    for entry, key in zip(trials, expected, strict=True):
        if (
            not isinstance(entry, dict)
            or entry.keys() != {"case", "repeat", "variant", "sha256"}
            or type(entry["repeat"]) is not int
            or (entry["case"], entry["repeat"], entry["variant"]) != key
            or not _is_pin(entry["sha256"])
        ):
            raise error
    return trials


def _read_case(root, case, pin, models):
    fixture = contracts.json_object(
        _read(root, f"fixtures/{case}.json", pin, "fixture")
    )
    if (
        fixture.keys() != {"schema_version", "request", "findings"}
        or fixture["schema_version"] != VERSION
    ):
        raise contracts.DelegationError(
            "invalid_fixture", "The protected fixture is invalid."
        )
    criteria = {
        variant: json.dumps({**fixture, "model_digest": model}, sort_keys=True).encode()
        for variant, model in models.items()
    }
    verify.parse_criteria(criteria["baseline"])
    return criteria


def _sample(evidence, criteria, digest, version, seen):
    data = contracts.json_object(evidence)
    if data.keys() == {"code", "message"}:
        if (
            not isinstance(data["code"], str)
            or data["code"] not in RUNTIME_ERRORS
            or not isinstance(data["message"], str)
            or not data["message"]
        ):
            raise contracts.DelegationError(
                "invalid_evidence", "Unrecognized delegation failure record."
            )
        return {"outcome": "runtime_failure", "code": data["code"], "elapsed_ms": None}
    review = verify.verify(evidence, criteria, digest)
    observation = data["result"]["observation"]
    if observation["ollama_version"] != version:
        raise contracts.DelegationError(
            "runtime_mismatch", "A trial used a different Ollama version."
        )
    attempt = review["attempt_id"]
    if attempt in seen:
        raise contracts.DelegationError(
            "duplicate_attempt", "A successful delegation record was reused."
        )
    seen.add(attempt)
    return {"outcome": review["outcome"], "elapsed_ms": observation["elapsed_ms"]}


def evaluate(root, protocol_pin, submissions_pin):
    root = root.resolve(strict=True)
    protocol = _protocol(_read(root, "protocol.json", protocol_pin, "protocol"))
    manifest = _read(root, "submissions.json", submissions_pin, "submissions")
    trials = iter(_trials(manifest, protocol, protocol_pin))
    env_pin = protocol["environment_sha256"]
    environment = contracts.json_object(
        _read(root, "environment.json", env_pin, "environment")
    )
    version = environment.get("ollama_version")
    if not isinstance(version, str) or not version:
        raise contracts.DelegationError(
            "invalid_environment", "Pin the Ollama version in the environment."
        )
    criteria = {
        case: _read_case(root, case, pin, protocol["models"])
        for case, pin in protocol["cases"].items()
    }
    variants = {name: {"pass": 0, "fail": 0, "runtime_failure": 0} for name in VARIANTS}
    pairs = {
        name: 0
        for name in (
            "both_pass",
            "baseline_only_pass",
            "candidate_only_pass",
            "neither_pass",
            "incomplete",
        )
    }
    timing = {variant: [] for variant in VARIANTS}
    seen = set()
    samples = []
    for case, repeat, order in _pairs(protocol):
        pair = {}
        for variant in order:
            trial = next(trials)
            evidence = _read(
                root,
                f"runs/{case}/{repeat}/{variant}.json",
                trial["sha256"],
                "evidence",
            )
            sample = _sample(
                evidence, criteria[case][variant], trial["sha256"], version, seen
            )
            samples.append({**trial, **sample})
            variants[variant][sample["outcome"]] += 1
            pair[variant] = sample
        passes = tuple(name for name in VARIANTS if pair[name]["outcome"] == "pass")
        if any(sample["outcome"] == "runtime_failure" for sample in pair.values()):
            pairs["incomplete"] += 1
        elif passes == VARIANTS:
            pairs["both_pass"] += 1
            for name in VARIANTS:
                timing[name].append(pair[name]["elapsed_ms"])
        elif passes:
            pairs[f"{passes[0]}_only_pass"] += 1
        else:
            pairs["neither_pass"] += 1
    return {
        "schema_version": VERSION,
        "protocol_sha256": protocol_pin,
        "submissions_sha256": submissions_pin,
        "environment_sha256": env_pin,
        "variants": variants,
        "pairs": pairs,
        "paired_latency_ms": {
            "pairs": pairs["both_pass"],
            **{
                f"{name}_median": median(values) if values else None
                for name, values in timing.items()
            },
        },
        "trials": samples,
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Place protocol.json, submissions.json and environment.json at the root. "
            "Use fixtures/<case>.json for criteria and "
            "runs/<case>/<repeat>/<variant>.json for delegation records. "
            "List submitted trials in alternating baseline/candidate order."
        ),
    )
    parser.add_argument(
        "--root",
        required=True,
        type=Path,
        help="Experiment directory with pinned protocol, fixtures, environment, and trials.",
    )
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--submissions-sha256", required=True)
    options = parser.parse_args()
    if not all(
        _is_pin(pin) for pin in (options.protocol_sha256, options.submissions_sha256)
    ):
        parser.error("Supply lowercase hexadecimal SHA-256 pins for both documents.")
    try:
        report = evaluate(
            options.root, options.protocol_sha256, options.submissions_sha256
        )
    except contracts.DelegationError as error:
        print(json.dumps({"code": error.code, "message": str(error)}))
    except (OSError, TypeError, ValueError, RecursionError):
        print(
            json.dumps(
                {
                    "code": "invalid_input",
                    "message": "Could not read the experiment inputs.",
                }
            )
        )
    else:
        print(json.dumps(report, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
