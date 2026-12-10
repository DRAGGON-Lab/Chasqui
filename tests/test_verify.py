import hashlib
import io
import json
import subprocess
import sys

import pytest

MODEL = "a" * 64
CANONICAL_REQUEST = (
    b'{"context":"The widget must be blue.","objective":"Extract the color."}'
)
REQUEST_HASH = hashlib.sha256(CANONICAL_REQUEST).hexdigest()


@pytest.fixture
def artifacts():
    return (
        {
            "schema_version": "0.1",
            "request_sha256": REQUEST_HASH,
            "result": {
                "proposal": {
                    "summary": "Color",
                    "findings": ["color=blue"],
                    "limitations": [],
                },
                "observation": {
                    "attempt_id": "b" * 32,
                    "loaded_model_digest": MODEL,
                    "model": "synthetic-model",
                    "ollama_version": "synthetic",
                    "elapsed_ms": 12,
                },
            },
        },
        {
            "schema_version": "0.1",
            "request": {
                "objective": "Extract the color.",
                "context": "The widget must be blue.",
            },
            "model_digest": MODEL,
            "findings": {"color": "color=blue"},
        },
    )


def run_verifier(tmp_path, record, criteria, *, pin=None):
    evidence = json.dumps(record).encode()
    criteria_path = tmp_path / "criteria.json"
    criteria_path.write_bytes(json.dumps(criteria).encode())
    digest = pin or hashlib.sha256(evidence).hexdigest()
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "chasqui.verify",
            "--criteria",
            str(criteria_path),
            "--evidence-sha256",
            digest,
        ],
        input=evidence,
        capture_output=True,
        timeout=5,
        check=False,
    )
    return run, evidence, criteria_path.read_bytes()


def test_offline_verifier_replays_the_same_pinned_evidence(tmp_path, artifacts):
    record, criteria = artifacts
    first, evidence, criteria_bytes = run_verifier(tmp_path, record, criteria)
    second, _, _ = run_verifier(tmp_path, record, criteria)
    assert first.returncode == second.returncode == 0
    assert not first.stderr
    assert first.stdout == second.stdout
    report = json.loads(first.stdout)
    assert report["outcome"] == "pass"
    assert report["checks"] == {"color": "pass"}
    assert report["request_sha256"] == REQUEST_HASH
    assert report["evidence_sha256"] == hashlib.sha256(evidence).hexdigest()
    assert report["criteria_sha256"] == hashlib.sha256(criteria_bytes).hexdigest()
    assert b"color=blue" not in first.stdout


@pytest.mark.parametrize("evidence_mode", [False, True])
def test_producer_preserves_default_output_and_binds_evidence(
    monkeypatch, capsys, artifacts, evidence_mode
):
    from chasqui import client

    record, criteria = artifacts

    async def delegate(request, digest, *, model):
        assert request == criteria["request"]
        assert digest == MODEL
        return record["result"]

    argv = ["chasqui-delegate", "--model-digest", MODEL]
    if evidence_mode:
        argv.append("--evidence")
    monkeypatch.setattr(client, "delegate", delegate)
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.TextIOWrapper(io.BytesIO(json.dumps(criteria["request"]).encode())),
    )

    assert client.main() == 0
    stdout = capsys.readouterr().out
    assert json.loads(stdout) == (record if evidence_mode else record["result"])
    assert "The widget must be blue." not in stdout


@pytest.mark.parametrize(
    ("findings", "check", "unexpected"),
    [
        (["color=red"], "fail", 1),
        (["color=blue", "color=red"], "pass", 1),
        (["color=blue", "color=blue"], "pass", 1),
    ],
)
def test_conflicting_or_incorrect_findings_fail(
    tmp_path, artifacts, findings, check, unexpected
):
    record, criteria = artifacts
    record["result"]["proposal"]["findings"] = findings
    run, _, _ = run_verifier(tmp_path, record, criteria)
    assert run.returncode == 1
    report = json.loads(run.stdout)
    assert report["outcome"] == "fail"
    assert report["checks"] == {"color": check}
    assert report["unexpected_finding_count"] == unexpected


@pytest.mark.parametrize(
    ("field", "error"),
    [
        ("pin", "evidence_digest_mismatch"),
        ("request", "request_mismatch"),
        ("model_digest", "model_identity_mismatch"),
        ("findings", "invalid_criteria"),
    ],
)
def test_refuses_unbound_evidence_and_empty_criteria(tmp_path, artifacts, field, error):
    record, criteria = artifacts
    pin = None
    if field == "pin":
        pin = "0" * 64
    elif field == "request":
        criteria[field]["context"] = "The widget must be red."
    elif field == "model_digest":
        criteria[field] = "c" * 64
    else:
        criteria[field] = {}
    run, _, _ = run_verifier(tmp_path, record, criteria, pin=pin)
    assert run.returncode == 2
    assert json.loads(run.stdout)["code"] == error
