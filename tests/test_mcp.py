import json
import subprocess
import sys

import pytest

DIGEST = "a" * 64
ARGUMENTS = {
    "objective": "Extract the requirements",
    "context": "The widget must be blue.",
}


def request(identifier, method, **params):
    return {"jsonrpc": "2.0", "id": identifier, "method": method, "params": params}


def session(*requests, mock=None, protocol_version="2025-11-25", model=None):
    command = [sys.executable, "-m", "chasqui.mcp"]
    if mock is not None:
        command = [sys.executable, "-c", mock]
    if model is not None:
        command.extend(["--model", model])
    messages = [
        request(
            1,
            "initialize",
            protocolVersion=protocol_version,
            clientInfo={"name": "test", "version": "1.0"},
            capabilities={},
        ),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        *requests,
    ]
    run = subprocess.run(
        [*command, "--model-digest", DIGEST],
        input="".join(json.dumps(message) + "\n" for message in messages),
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert run.returncode == 0, run.stderr
    assert not run.stderr
    return {line["id"]: line for line in map(json.loads, run.stdout.splitlines())}


def test_discovers_one_tool_and_rejects_extra_arguments_before_inference():
    replies = session(
        request(2, "tools/list"),
        request(
            3,
            "tools/call",
            name="delegate",
            arguments={**ARGUMENTS, "path": "/some/path"},
        ),
        request(4, "tools/call", name="unknown", arguments=ARGUMENTS),
    )

    assert replies[1]["result"]["protocolVersion"] == "2025-11-25"
    assert [tool["name"] for tool in replies[2]["result"]["tools"]] == ["delegate"]
    assert replies[3]["result"]["isError"] is True
    assert replies[3]["result"]["structuredContent"]["code"] == "invalid_request"
    assert replies[4]["error"]["code"] == -32602


def test_operator_can_pin_a_different_installed_model():
    mock = """
from chasqui import mcp, ollama
from unittest.mock import patch

target = "mimo-v2.6:9b"
local_target = f"{target}:local"

def request(path, *, payload=None, limit, deadline):
    if path == "/api/status":
        return {"cloud": {"disabled": True}}
    if path == "/api/version":
        return {"version": "0.40.21"}
    if path in ("/api/tags", "/api/ps"):
        return {"models": [
            {"name": ollama.MODEL, "digest": "b" * 64},
            {"name": target, "digest": "a" * 64},
        ]}
    assert path == "/api/chat"
    assert payload["model"] == local_target
    assert "tools" not in payload
    return {
        "model": local_target, "done": True, "done_reason": "stop",
        "message": {
            "role": "assistant", "content": '{"summary":"ok","findings":[],"limitations":[]}'
        }
    }

with patch.object(ollama, "_request", side_effect=request):
    mcp.main()
"""
    replies = session(
        request(2, "tools/call", name="delegate", arguments=ARGUMENTS),
        mock=mock,
        model="mimo-v2.6:9b",
    )
    body = replies[2]["result"]["structuredContent"]
    assert body["observation"]["model"] == "mimo-v2.6:9b"
    assert body["observation"]["loaded_model_digest"] == DIGEST


@pytest.mark.parametrize("version", ["2025-11-25", "2025-06-18", "2025-03-26"])
def test_advertises_delegation_contract_and_preserves_legacy_results(version):
    replies = session(
        request(2, "tools/list"),
        request(3, "tools/call", name="delegate", arguments={**ARGUMENTS, "extra": 0}),
        protocol_version=version,
    )
    tool = replies[2]["result"]["tools"][0]
    result = replies[3]["result"]
    assert tool["inputSchema"]["$id"] == "urn:chasqui:delegate:request:0.1"
    assert result["isError"] is True
    failure = json.loads(result["content"][0]["text"])
    assert failure["code"] == "invalid_request"
    if version == "2025-03-26":
        assert "outputSchema" not in tool
        assert "structuredContent" not in result
    else:
        schema = tool["outputSchema"]
        assert schema["$id"] == "urn:chasqui:delegate:result:0.1"
        assert schema["type"] == "object"
        assert [set(shape["required"]) for shape in schema["oneOf"]] == [
            {"proposal", "observation"},
            {"code", "message"},
        ]
        assert result["structuredContent"] == failure


def test_enforces_text_limits_before_contacting_provider():
    mock = """
from chasqui import mcp, ollama
from unittest.mock import patch

failure = ollama.DelegationError("unavailable", "test transport")
with patch.object(ollama, "_request", side_effect=failure) as transport:
    mcp.main()
    assert transport.call_count == 1
    assert transport.call_args.args == ("/api/status",)
"""
    bad_inputs = [
        {"objective": " \t", "context": ""},
        {"objective": "Review", "context": 1},
        {"objective": "x" * 513, "context": ""},
        {"objective": "Review", "context": "x" * 2049},
        {"objective": "x", "context": "🚀" * 1024},
        {"objective": "Review", "context": "\ud800"},
    ]
    calls = [
        request(index, "tools/call", name="delegate", arguments=arguments)
        for index, arguments in enumerate(bad_inputs, start=2)
    ]
    at_limit = {"objective": "xxxx", "context": "é" * 2046}
    limit_id = len(calls) + 2
    calls.append(request(limit_id, "tools/call", name="delegate", arguments=at_limit))
    replies = session(*calls, mock=mock)
    for index in range(2, 2 + len(bad_inputs)):
        result = replies[index]["result"]
        assert result["isError"] is True
        assert result["structuredContent"]["code"] == "invalid_request"
    assert replies[limit_id]["result"]["structuredContent"]["code"] == "unavailable"


def test_delegates_once_and_returns_structured_proposal():
    mock = """
from chasqui import mcp, ollama
from unittest.mock import patch
import json

def request(path, *, payload=None, limit, deadline):
    if path == "/api/status":
        return {"cloud": {"disabled": True}}
    if path == "/api/version":
        return {"version": "0.40.21"}
    if path in ("/api/tags", "/api/ps"):
        return {"models": [{"name": ollama.MODEL, "digest": "a" * 64}]}
    assert path == "/api/chat"
    assert payload["model"] == "qwen3.6:35b-mlx:local"
    assert "tools" not in payload and not payload["truncate"]
    assert payload["options"]["num_predict"] == 1024
    assert len(payload["messages"]) == 2
    task = json.loads(payload["messages"][1]["content"])
    assert task["context"] == "The widget must be blue."
    proposal = {"summary": "Widget requirement", "findings": ["Blue"], "limitations": []}
    return {
        "model": f"{ollama.MODEL}:local",
        "done": True,
        "done_reason": "stop",
        "message": {"role": "assistant", "content": json.dumps(proposal)},
    }

with patch.object(ollama, "_request", side_effect=request) as transport:
    mcp.main()
    assert [call.args[0] for call in transport.call_args_list] == [
        "/api/status", "/api/version", "/api/tags", "/api/chat", "/api/ps"
    ]
"""
    call = request(3, "tools/call", name="delegate", arguments=ARGUMENTS)
    replies = session(request(2, "tools/list"), call, mock=mock)
    schema = replies[2]["result"]["tools"][0]["outputSchema"]["oneOf"][0]
    result = replies[3]["result"]
    assert not result["isError"]
    body = result["structuredContent"]
    assert body.keys() == schema["properties"].keys()
    assert (
        body["proposal"].keys() == schema["properties"]["proposal"]["properties"].keys()
    )
    assert (
        body["observation"].keys()
        == schema["properties"]["observation"]["properties"].keys()
    )
    assert body["proposal"]["findings"] == ["Blue"]
    assert body["observation"]["loaded_model_digest"] == DIGEST
    assert json.loads(result["content"][0]["text"]) == body


@pytest.mark.parametrize(
    ("cloud_disabled", "version", "digest", "remote_host", "failure"),
    [
        (False, "0.40.21", DIGEST, "", "locality_unverified"),
        (True, "0.40.20", DIGEST, "", "unsupported_backend"),
        (True, "0.40.21", "b" * 64, "", "model_identity_mismatch"),
        (True, "0.40.21", None, "", "model_unavailable"),
        (True, "0.40.21", DIGEST, "https://example.invalid", "locality_unverified"),
    ],
)
def test_blocks_inference_when_preflight_fails(
    monkeypatch, cloud_disabled, version, digest, remote_host, failure
):
    from chasqui import ollama

    def request(path, **kwargs):
        if path == "/api/status":
            return {"cloud": {"disabled": cloud_disabled}}
        if path == "/api/version":
            return {"version": version}
        assert path == "/api/tags"
        model = {"name": ollama.MODEL, "digest": digest, "remote_host": remote_host}
        return {"models": [model] if digest else []}

    monkeypatch.setattr(ollama, "_request", request)

    with pytest.raises(ollama.DelegationError) as observed:
        ollama.delegate(ARGUMENTS, DIGEST)
    assert observed.value.code == failure
    if failure == "model_identity_mismatch":
        assert "/api/tags" in str(observed.value)


@pytest.mark.parametrize(
    ("content", "tool_calls", "loaded_digest", "failure"),
    [
        ("not JSON", None, DIGEST, "invalid_response"),
        (
            '{"summary":"ok","findings":[],"limitations":[],"extra":0}',
            None,
            DIGEST,
            "invalid_response",
        ),
        (
            '{"summary":"ok","findings":[1],"limitations":[]}',
            None,
            DIGEST,
            "invalid_response",
        ),
        (
            r'{"summary":"\ud800","findings":[],"limitations":[]}',
            None,
            DIGEST,
            "invalid_response",
        ),
        (
            '{"summary":"ok","findings":[],"limitations":[]}',
            [{"function": {}}],
            DIGEST,
            "invalid_response",
        ),
        (
            '{"summary":"ok","findings":[],"limitations":[]}',
            None,
            "b" * 64,
            "model_identity_mismatch",
        ),
    ],
)
def test_discards_bad_inference_results(
    monkeypatch, content, tool_calls, loaded_digest, failure
):
    from chasqui import ollama

    replies = {
        "/api/status": {"cloud": {"disabled": True}},
        "/api/version": {"version": "0.40.21"},
        "/api/tags": {"models": [{"name": ollama.MODEL, "digest": DIGEST}]},
        "/api/chat": {
            "model": f"{ollama.MODEL}:local",
            "done": True,
            "done_reason": "stop",
            "message": {
                "role": "assistant",
                "content": content,
                "tool_calls": tool_calls,
            },
        },
        "/api/ps": {"models": [{"name": ollama.MODEL, "digest": loaded_digest}]},
    }
    monkeypatch.setattr(ollama, "_request", lambda path, **kwargs: replies[path])

    with pytest.raises(ollama.DelegationError) as observed:
        ollama.delegate(ARGUMENTS, DIGEST)
    assert observed.value.code == failure
    if failure == "model_identity_mismatch":
        assert "/api/ps" in str(observed.value)


def test_deadline_returns_typed_failure():
    mock = """
from chasqui import mcp, ollama
from unittest.mock import patch
import time

def stalled(*args, **kwargs):
    time.sleep(5)

with patch.object(ollama, "TIMEOUT", 0.05), patch.object(ollama, "_request", stalled):
    mcp.main()
"""
    call = request(2, "tools/call", name="delegate", arguments=ARGUMENTS)
    result = session(call, mock=mock)[2]["result"]
    assert result["isError"]
    assert result["structuredContent"]["code"] == "timeout"
