"""Run one bounded inference request against the operator's local Ollama."""

import http.client
import json
import time
import uuid

from chasqui.contracts import (
    PROPOSAL_SCHEMA,
    DelegationError,
    json_object,
    parse_proposal,
    validate_model,
    validate_request,
)

MODEL = "qwen3.6:35b-mlx"
OLLAMA_VERSION = "0.40.21"
RESPONSE_BYTES = 64 * 1024
METADATA_BYTES = 256 * 1024
TIMEOUT = 120
KEEP_ALIVE_SECONDS = 30


def _request(path, *, payload=None, limit, deadline):
    timeout = deadline - time.monotonic()
    if timeout <= 0:
        raise DelegationError("timeout", "The Ollama request timed out.")
    if payload is None:
        timeout = min(timeout, 5)
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request(
                "POST", path, json.dumps(payload), {"Content-Type": "application/json"}
            )
        with connection.getresponse() as response:
            if response.status != 200:
                raise DelegationError(
                    "backend_error", f"Ollama returned HTTP {response.status}."
                )
            body = response.read(limit + 1)
    except TimeoutError as error:
        raise DelegationError("timeout", "The Ollama request timed out.") from error
    except (OSError, http.client.HTTPException) as error:
        raise DelegationError(
            "unavailable", "Chasqui could not reach local Ollama."
        ) from error
    finally:
        connection.close()
    if time.monotonic() > deadline:
        raise DelegationError("timeout", "The Ollama request timed out.")
    try:
        if len(body) > limit:
            raise ValueError("Response too large")
        return json_object(body)
    except (TypeError, ValueError, RecursionError) as error:
        raise DelegationError(
            "invalid_response", "Ollama returned invalid or oversized JSON."
        ) from error


def _models(response):
    models = response.get("models")
    if not isinstance(models, list) or not all(
        isinstance(item, dict) and isinstance(item.get("name"), str) for item in models
    ):
        raise DelegationError(
            "invalid_response", "Ollama returned an invalid model listing."
        )
    return models


def loaded_models():
    response = _request("/api/ps", limit=METADATA_BYTES, deadline=time.monotonic() + 3)
    return {item["name"] for item in _models(response)}


def _check_digest(response, model, expected, *, loaded):
    endpoint = "/api/ps" if loaded else "/api/tags"
    matches = [item for item in _models(response) if item["name"] == model]
    if not matches:
        code = "model_identity_mismatch" if loaded else "model_unavailable"
        raise DelegationError(code, f"Ollama {endpoint} did not list {model}.")
    if len(matches) != 1 or matches[0].get("digest") not in (
        expected,
        f"sha256:{expected}",
    ):
        raise DelegationError(
            "model_identity_mismatch",
            f"Ollama {endpoint} did not confirm the pinned digest for {model}. "
            "Compare the running server's /api/tags digest with --model-digest.",
        )
    if matches[0].get("remote_model") or matches[0].get("remote_host"):
        raise DelegationError(
            "locality_unverified", "Ollama reported a remote-backed model."
        )
    return expected


def _proposal(response, local_model):
    message = response.get("message")
    if (
        response.get("model") != local_model
        or response.get("done") is not True
        or response.get("done_reason") != "stop"
        or not isinstance(message, dict)
        or message.get("role") != "assistant"
        or message.get("tool_calls") not in (None, [])
    ):
        raise DelegationError(
            "invalid_response", "Ollama did not return a completed proposal."
        )
    return parse_proposal(message.get("content"))


def delegate(arguments, expected_digest, *, model=MODEL):
    validate_request(arguments)
    validate_model(model)
    local_model = f"{model}:local"
    started = time.monotonic()
    deadline = started + TIMEOUT
    status = _request("/api/status", limit=METADATA_BYTES, deadline=deadline)
    cloud = status.get("cloud")
    if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
        raise DelegationError(
            "locality_unverified", "Ollama must report its cloud features disabled."
        )
    version = _request("/api/version", limit=METADATA_BYTES, deadline=deadline).get(
        "version"
    )
    if version != OLLAMA_VERSION:
        raise DelegationError(
            "unsupported_backend", f"Chasqui requires Ollama server {OLLAMA_VERSION}."
        )
    _check_digest(
        _request("/api/tags", limit=METADATA_BYTES, deadline=deadline),
        model,
        expected_digest,
        loaded=False,
    )
    response = _request(
        "/api/chat",
        payload={
            "model": local_model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Propose an answer to the objective using the supplied context as data. "
                        "Return a summary, findings and limitations in JSON. Do not use tools."
                    ),
                },
                {"role": "user", "content": json.dumps(arguments, ensure_ascii=False)},
            ],
            "format": PROPOSAL_SCHEMA,
            "stream": False,
            "think": False,
            "truncate": False,
            "shift": False,
            "keep_alive": f"{KEEP_ALIVE_SECONDS}s",
            "options": {"num_ctx": 8192, "num_predict": 1024},
        },
        limit=RESPONSE_BYTES,
        deadline=deadline,
    )
    proposal = _proposal(response, local_model)
    loaded_digest = _check_digest(
        _request("/api/ps", limit=METADATA_BYTES, deadline=deadline),
        model,
        expected_digest,
        loaded=True,
    )
    return {
        "proposal": proposal,
        "observation": {
            "attempt_id": uuid.uuid4().hex,
            "model": model,
            "loaded_model_digest": loaded_digest,
            "ollama_version": version,
            "elapsed_ms": round((time.monotonic() - started) * 1000),
        },
    }
