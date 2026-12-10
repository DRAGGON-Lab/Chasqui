import asyncio
import json
import subprocess
import sys

import pytest

DIGEST = "a" * 64
ARGUMENTS = {"objective": "Extract the requirement.", "context": "Use blue."}


def test_cli_rejects_an_invalid_request_as_json():
    run = subprocess.run(
        [sys.executable, "-m", "chasqui.client", "--model-digest", DIGEST],
        input='{"objective":"Extract the requirement.","context":[]}',
        text=True,
        capture_output=True,
        timeout=5,
        check=False,
    )

    assert run.returncode == 1
    assert not run.stderr
    assert json.loads(run.stdout)["code"] == "invalid_request"


FAKE_SERVER = """
import json
import sys
import time
from chasqui import contracts

def receive(method):
    message = json.loads(sys.stdin.readline())
    assert message["jsonrpc"] == "2.0" and message["method"] == method
    return message

def send(request, result):
    print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)

mode = sys.argv[1]
initialize = receive("initialize")
assert initialize["params"]["protocolVersion"] == "2025-11-25"
if mode == "wrong_id":
    initialize["id"] = 100
send(initialize, {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}}})
assert "id" not in receive("notifications/initialized")
send(receive("tools/list"), {"tools": [{
    "name": "delegate",
    "inputSchema": contracts.REQUEST_SCHEMA,
    "outputSchema": contracts.RESULT_SCHEMA if mode != "wrong_schema" else {},
}]})
call = receive("tools/call")
assert call["params"] == {
    "name": "delegate",
    "arguments": {"objective": "Extract the requirement.", "context": "Use blue."},
}
if mode == "stall":
    time.sleep(10)
body = {
    "proposal": {"summary": "Requirement", "findings": ["Blue"], "limitations": []},
    "observation": {
        "attempt_id": "b" * 32,
        "model": sys.argv[2],
        "loaded_model_digest": ("c" if mode == "wrong_digest" else "a") * 64,
        "ollama_version": "synthetic",
        "elapsed_ms": True if mode == "bad_observation" else 12,
    },
}
if mode == "failure":
    body = {"code": "model_unavailable", "message": "The pinned model is not installed."}
if mode == "bad_proposal":
    body["proposal"]["unexpected"] = "extra field"
send(call, {"isError": mode == "failure", "structuredContent": body})
assert sys.stdin.readline() == ""
"""


@pytest.mark.parametrize(
    ("mode", "code"),
    [
        ("success", None),
        ("wrong_id", "mcp_protocol_error"),
        ("wrong_schema", "mcp_protocol_error"),
        ("wrong_digest", "invalid_response"),
        ("bad_observation", "invalid_response"),
        ("bad_proposal", "invalid_response"),
        ("failure", "model_unavailable"),
        ("stall", "timeout"),
    ],
)
def test_one_shot_client_validates_stdio_and_reaps_worker(monkeypatch, mode, code):
    from chasqui import client, contracts

    async def check():
        processes = []

        async def start(digest, model):
            assert digest == DIGEST
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                FAKE_SERVER,
                mode,
                model,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            processes.append(process)
            return process

        monkeypatch.setattr(client, "_start_server", start)
        if code is None:
            result = await client.delegate(ARGUMENTS, DIGEST, timeout=2)
            assert result["proposal"]["findings"] == ["Blue"]
            assert result["observation"]["elapsed_ms"] == 12
            assert processes[0].returncode == 0
        else:
            with pytest.raises(contracts.DelegationError) as observed:
                await client.delegate(
                    ARGUMENTS, DIGEST, timeout=0.5 if mode == "stall" else 2
                )
            assert observed.value.code == code
        assert len(processes) == 1
        assert processes[0].returncode is not None

    asyncio.run(check())
