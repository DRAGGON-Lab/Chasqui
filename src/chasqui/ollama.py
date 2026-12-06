"""Run one bounded inference request against the operator's local Ollama."""

import http.client
import json
import time
import uuid

MODEL = "qwen3.6:35b-mlx"
LOCAL_MODEL = f"{MODEL}:local"
OLLAMA_VERSION = "0.40.21"
OBJECTIVE_LIMIT = 512
CONTEXT_LIMIT = 2048
INPUT_BYTES = 4096
RESPONSE_BYTES = 64 * 1024
METADATA_BYTES = 256 * 1024
TIMEOUT = 120

PROPOSAL_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "minLength": 1, "maxLength": 1024},
        "findings": {
            "type": "array",
            "maxItems": 8,
            "items": {"type": "string", "maxLength": 512},
        },
        "limitations": {
            "type": "array",
            "maxItems": 8,
            "items": {"type": "string", "maxLength": 512},
        },
    },
    "required": ["summary", "findings", "limitations"],
    "additionalProperties": False,
}


class DelegationError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(_value):
    raise ValueError("Invalid JSON constant")


def json_object(raw):
    result = json.loads(
        raw, object_pairs_hook=_object, parse_constant=_invalid_constant
    )
    if not isinstance(result, dict):
        raise TypeError("Expected a JSON object")
    return result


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


def _validate_input(arguments):
    if not isinstance(arguments, dict) or set(arguments) != {"objective", "context"}:
        raise DelegationError("invalid_request", "Supply only objective and context.")
    objective, context = arguments["objective"], arguments["context"]
    if (
        not isinstance(objective, str)
        or not objective.strip()
        or len(objective) > OBJECTIVE_LIMIT
    ):
        raise DelegationError(
            "invalid_request", "Supply a nonempty objective up to 512 characters."
        )
    if not isinstance(context, str) or len(context) > CONTEXT_LIMIT:
        raise DelegationError(
            "invalid_request", "Supply context as text up to 2,048 characters."
        )
    try:
        if len(objective.encode() + context.encode()) <= INPUT_BYTES:
            return
    except UnicodeError:
        pass
    raise DelegationError(
        "invalid_request", "Objective and context must fit in 4,096 UTF-8 bytes."
    )


def _check_digest(response, expected, *, loaded):
    endpoint = "/api/ps" if loaded else "/api/tags"
    models = response.get("models")
    if not isinstance(models, list) or not all(
        isinstance(item, dict) for item in models
    ):
        raise DelegationError(
            "invalid_response", "Ollama returned an invalid model listing."
        )
    matches = [item for item in models if item.get("name") == MODEL]
    if not matches:
        code = "model_identity_mismatch" if loaded else "model_unavailable"
        raise DelegationError(code, f"Ollama {endpoint} did not list {MODEL}.")
    if len(matches) != 1 or matches[0].get("digest") not in (
        expected,
        f"sha256:{expected}",
    ):
        raise DelegationError(
            "model_identity_mismatch",
            f"Ollama {endpoint} did not confirm the pinned digest for {MODEL}. "
            "Compare the running server's /api/tags digest with --model-digest.",
        )
    if matches[0].get("remote_model") or matches[0].get("remote_host"):
        raise DelegationError(
            "locality_unverified", "Ollama reported a remote-backed model."
        )
    return expected


def _proposal(response):
    message = response.get("message")
    if (
        response.get("model") != LOCAL_MODEL
        or response.get("done") is not True
        or response.get("done_reason") != "stop"
        or not isinstance(message, dict)
        or message.get("role") != "assistant"
        or message.get("tool_calls") not in (None, [])
    ):
        raise DelegationError(
            "invalid_response", "Ollama did not return a completed proposal."
        )
    try:
        proposal = json_object(message["content"])
        if set(proposal) != set(PROPOSAL_SCHEMA["required"]):
            raise ValueError("Unexpected proposal fields")
        summary = proposal["summary"]
        if not isinstance(summary, str) or not summary.strip() or len(summary) > 1024:
            raise ValueError("Invalid summary")
        for key in ("findings", "limitations"):
            items = proposal[key]
            if (
                not isinstance(items, list)
                or len(items) > 8
                or any(not isinstance(item, str) or len(item) > 512 for item in items)
            ):
                raise ValueError("Invalid proposal list")
        json.dumps(proposal, ensure_ascii=False).encode("utf-8")
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        raise DelegationError(
            "invalid_response", "Ollama returned an invalid proposal."
        ) from error
    return proposal


def delegate(arguments, expected_digest):
    _validate_input(arguments)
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
        expected_digest,
        loaded=False,
    )
    response = _request(
        "/api/chat",
        payload={
            "model": LOCAL_MODEL,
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
            "keep_alive": "30s",
            "options": {"num_ctx": 8192, "num_predict": 1024},
        },
        limit=RESPONSE_BYTES,
        deadline=deadline,
    )
    proposal = _proposal(response)
    loaded_digest = _check_digest(
        _request("/api/ps", limit=METADATA_BYTES, deadline=deadline),
        expected_digest,
        loaded=True,
    )
    return {
        "proposal": proposal,
        "observation": {
            "attempt_id": uuid.uuid4().hex,
            "model": MODEL,
            "loaded_model_digest": loaded_digest,
            "ollama_version": version,
            "elapsed_ms": round((time.monotonic() - started) * 1000),
        },
    }
