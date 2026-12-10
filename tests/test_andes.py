import hashlib
import json
import subprocess
import sys

import pytest


def test_identity_command_pins_exact_input_bytes(tmp_path):
    evidence = tmp_path / "evidence.json"
    criteria = tmp_path / "criteria.json"
    evidence.write_bytes(b"{}\n")
    criteria.write_bytes(b"{}")
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "chasqui.andes",
            "identity",
            "--evidence",
            str(evidence),
            "--criteria",
            str(criteria),
        ],
        capture_output=True,
        check=False,
        timeout=5,
    )
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)
    assert result["inputs"] == {
        "chasqui-evidence": hashlib.sha256(b"{}\n").hexdigest(),
        "chasqui-criteria": hashlib.sha256(b"{}").hexdigest(),
    }
    assert result["source"]["kind"] == "snapshot"
    assert len(result["source"]["snapshot_sha256"]) == 64


@pytest.fixture
def review_inputs():
    model = "a" * 64
    request = {"objective": "Extract the color.", "context": "Use blue."}
    request_hash = hashlib.sha256(
        b'{"context":"Use blue.","objective":"Extract the color."}'
    ).hexdigest()
    evidence = json.dumps(
        {
            "schema_version": "0.1",
            "request_sha256": request_hash,
            "result": {
                "proposal": {
                    "summary": "Color",
                    "findings": ["color=blue"],
                    "limitations": [],
                },
                "observation": {
                    "attempt_id": "b" * 32,
                    "loaded_model_digest": model,
                    "model": "local-model",
                    "ollama_version": "0.40.21",
                    "elapsed_ms": 12,
                },
            },
        }
    ).encode()
    criteria = json.dumps(
        {
            "schema_version": "0.1",
            "request": request,
            "model_digest": model,
            "findings": {"color": "color=blue"},
        }
    ).encode()
    return evidence, criteria


@pytest.mark.parametrize("wrong_expectation", [False, True])
def test_measurement_has_exact_output_bindings(
    tmp_path, review_inputs, wrong_expectation
):
    from chasqui import andes

    evidence, criteria = review_inputs
    if wrong_expectation:
        criteria = criteria.replace(b"color=blue", b"color=red")
    identity = andes.input_identity(evidence, criteria)
    contract = {
        "kind": "task_contract",
        "project_id": "f8045dcc-cdc2-4a3b-b54a-ab91f815bf09",
        "task_id": "synthetic",
        "owner": {"id": "operator", "type": "human"},
        **identity,
        "criteria": [
            {
                "id": "fixture",
                "checks": [
                    {"id": "check", "evidence_type": "measurement", "purpose": "check"},
                ],
            }
        ],
    }
    with pytest.raises(andes.contracts.DelegationError) as changed:
        andes._observation(contract, "0" * 64, "check", evidence + b"\n", criteria)
    assert changed.value.code == "task_identity_mismatch"
    bundle = andes._observation(contract, "0" * 64, "check", evidence, criteria)
    receipt = json.loads(bundle["receipt.json"])
    assert receipt["outcome"] == ("failed" if wrong_expectation else "succeeded")
    assert receipt["producer"]["type"] == "tool"
    assert receipt["evidence_type"] == "measurement"
    assert (
        receipt["attempt_sha256"] == hashlib.sha256(bundle["attempt.json"]).hexdigest()
    )
    assert receipt["inputs"] == identity["inputs"]
    assert (
        receipt["outputs"][0]["sha256"]
        == hashlib.sha256(bundle["report.json"]).hexdigest()
    )
    for name, raw in bundle.items():
        (tmp_path / name).write_bytes(raw)
    assert andes._verified_bundle(tmp_path) == [
        bundle["attempt.json"],
        bundle["receipt.json"],
    ]
    (tmp_path / "report.json").write_bytes(b"{}\n")
    with pytest.raises(andes.contracts.DelegationError) as tampered:
        andes._verified_bundle(tmp_path)
    assert tampered.value.code == "artifact_digest_mismatch"


def test_observatory_requires_approval_of_the_exact_verified_selection(tmp_path):
    from chasqui import andes

    calls = []
    state = "verified"

    def validator(records, *, context, observatory=None):
        assert records == [b"contract", b"receipt"]
        assert context == b"operator context"
        calls.append(observatory)
        return {"status": state} if observatory is None else {"admitted": 2}

    records, context = [b"contract", b"receipt"], b"operator context"
    preview = andes._verify_selection(validator, records, context)
    assert calls == [None]
    with pytest.raises(andes.contracts.DelegationError) as mismatch:
        andes._verify_selection(
            validator, records, context, observatory=tmp_path, approval="0" * 64
        )
    assert mismatch.value.code == "import_selection_mismatch"
    assert calls == [None]
    selection = preview["selection_sha256"]
    state = "blocked"
    refused = andes._verify_selection(
        validator, records, context, observatory=tmp_path, approval=selection
    )
    assert refused["status"] == "blocked"
    assert calls == [None, None]
    state = "verified"
    imported = andes._verify_selection(
        validator, records, context, observatory=tmp_path, approval=selection
    )
    assert imported["observatory"] == {"admitted": 2}
    assert calls == [None, None, None, tmp_path]
