import hashlib
import json
import subprocess
import sys

import pytest


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) + "\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def comparison(tmp_path):
    request = {"objective": "Extract the color.", "context": "Use blue."}
    task_hash = hashlib.sha256(
        b'{"context":"Use blue.","objective":"Extract the color."}'
    ).hexdigest()
    models = {"baseline": "a" * 64, "candidate": "b" * 64}
    fixture_pin = write_json(
        tmp_path / "fixtures/color.json",
        {
            "schema_version": "0.1",
            "request": request,
            "findings": {"color": "color=blue"},
        },
    )
    env_pin = write_json(tmp_path / "environment.json", {"ollama_version": "0.40.21"})
    protocol_pin = write_json(
        tmp_path / "protocol.json",
        {
            "schema_version": "0.1",
            "cases": {"color": fixture_pin},
            "models": models,
            "repetitions": 2,
            "environment_sha256": env_pin,
        },
    )
    trials = []
    for index, (repeat, variant) in enumerate(
        [(1, "baseline"), (1, "candidate"), (2, "candidate"), (2, "baseline")]
    ):
        outcome = {
            "schema_version": "0.1",
            "request_sha256": task_hash,
            "result": {
                "proposal": {
                    "summary": "Color",
                    "findings": ["color=blue"],
                    "limitations": [],
                },
                "observation": {
                    "attempt_id": f"{index:032x}",
                    "loaded_model_digest": models[variant],
                    "model": "synthetic-model",
                    "ollama_version": "0.40.21",
                    "elapsed_ms": 10 + index,
                },
            },
        }
        if repeat == 2 and variant == "candidate":
            outcome = {"code": "timeout", "message": "Synthetic timeout."}
        evidence_pin = write_json(
            tmp_path / f"runs/color/{repeat}/{variant}.json", outcome
        )
        trials.append(
            {
                "case": "color",
                "repeat": repeat,
                "variant": variant,
                "sha256": evidence_pin,
            }
        )
    submissions = {
        "schema_version": "0.1",
        "protocol_sha256": protocol_pin,
        "trials": trials,
    }
    return protocol_pin, submissions


def run_evaluation(root, protocol_pin, submissions):
    submissions_pin = write_json(root / "submissions.json", submissions)
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "chasqui.evaluate",
            "--root",
            str(root),
            "--protocol-sha256",
            protocol_pin,
            "--submissions-sha256",
            submissions_pin,
        ],
        capture_output=True,
        check=False,
        timeout=5,
    )


def test_paired_report_keeps_runtime_failures_and_replays(tmp_path, comparison):
    first = run_evaluation(tmp_path, *comparison)
    second = run_evaluation(tmp_path, *comparison)
    assert first.returncode == second.returncode == 0, first.stderr
    assert first.stdout == second.stdout
    report = json.loads(first.stdout)
    assert report["variants"]["baseline"] == {
        "pass": 2,
        "fail": 0,
        "runtime_failure": 0,
    }
    assert report["variants"]["candidate"] == {
        "pass": 1,
        "fail": 0,
        "runtime_failure": 1,
    }
    assert report["pairs"]["both_pass"] == report["pairs"]["incomplete"] == 1
    assert report["paired_latency_ms"] == {
        "pairs": 1,
        "baseline_median": 10,
        "candidate_median": 11,
    }
    assert b"Use blue" not in first.stdout
    assert b"color=blue" not in first.stdout


def test_latency_uses_only_pairs_where_both_outputs_pass(tmp_path, comparison):
    protocol_pin, submissions = comparison
    file = tmp_path / "runs/color/1/candidate.json"
    record = json.loads(file.read_bytes())
    record["result"]["proposal"]["findings"] = ["color=red"]
    submissions["trials"][1]["sha256"] = write_json(file, record)
    run = run_evaluation(tmp_path, protocol_pin, submissions)
    assert run.returncode == 0
    report = json.loads(run.stdout)
    assert report["variants"]["candidate"]["fail"] == 1
    assert report["pairs"]["baseline_only_pass"] == 1
    assert report["paired_latency_ms"] == {
        "pairs": 0,
        "baseline_median": None,
        "candidate_median": None,
    }


@pytest.mark.parametrize(
    ("alteration", "code"),
    [
        ("protocol", "protocol_digest_mismatch"),
        ("fixture", "fixture_digest_mismatch"),
        ("order", "trial_roster_mismatch"),
        ("omission", "trial_roster_mismatch"),
        ("evidence", "evidence_digest_mismatch"),
        ("duplicate", "duplicate_attempt"),
        ("runtime_version", "runtime_mismatch"),
    ],
)
def test_cannot_silently_change_the_comparison(tmp_path, comparison, alteration, code):
    protocol_pin, submissions = comparison
    if alteration == "protocol":
        protocol_pin = "0" * 64
    elif alteration == "fixture":
        with (tmp_path / "fixtures/color.json").open("ab") as file:
            file.write(b" ")
    elif alteration == "order":
        submissions["trials"].reverse()
    elif alteration == "omission":
        submissions["trials"].pop()
    elif alteration == "evidence":
        with (tmp_path / "runs/color/1/baseline.json").open("ab") as file:
            file.write(b" ")
    else:
        file = tmp_path / "runs/color/2/baseline.json"
        tampered = json.loads(file.read_bytes())
        if alteration == "duplicate":
            tampered["result"]["observation"]["attempt_id"] = "0" * 32
        else:
            tampered["result"]["observation"]["ollama_version"] = "0.40.20"
        submissions["trials"][3]["sha256"] = write_json(file, tampered)
    run = run_evaluation(tmp_path, protocol_pin, submissions)
    assert run.returncode == 2
    assert json.loads(run.stdout)["code"] == code
