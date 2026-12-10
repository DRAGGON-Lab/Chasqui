"""Versioned request, proposal, and result contracts for local delegation."""

import hashlib
import json
import re

OBJECTIVE_LIMIT = 512
CONTEXT_LIMIT = 2048
INPUT_BYTES = 4096
SUMMARY_LIMIT = 1024
ITEM_LIMIT = 512
LIST_LIMIT = 8
VERIFICATION_VERSION = "0.1"
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
MODEL_TAG_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}:[a-z0-9][a-z0-9._-]{0,63}")


def _closed_object(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


REQUEST_SCHEMA = {
    "$id": "urn:chasqui:delegate:request:0.1",
    "description": f"A nonblank objective and context, together at most {INPUT_BYTES:,} UTF-8 bytes.",
    **_closed_object(
        {
            "objective": {
                "type": "string",
                "minLength": 1,
                "maxLength": OBJECTIVE_LIMIT,
            },
            "context": {"type": "string", "maxLength": CONTEXT_LIMIT},
        }
    ),
}

_PROPOSAL_LIST = {
    "type": "array",
    "maxItems": LIST_LIMIT,
    "items": {"type": "string", "maxLength": ITEM_LIMIT},
}
PROPOSAL_SCHEMA = {
    "$id": "urn:chasqui:delegate:proposal:0.1",
    **_closed_object(
        {
            "summary": {"type": "string", "minLength": 1, "maxLength": SUMMARY_LIMIT},
            "findings": _PROPOSAL_LIST,
            "limitations": _PROPOSAL_LIST,
        }
    ),
}

OBSERVATION_SCHEMA = _closed_object(
    {
        "attempt_id": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
        "model": {"type": "string", "minLength": 1},
        "loaded_model_digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "ollama_version": {"type": "string", "minLength": 1},
        "elapsed_ms": {"type": "integer", "minimum": 0},
    }
)
RESULT_SCHEMA = {
    "$id": "urn:chasqui:delegate:result:0.1",
    "type": "object",
    "oneOf": [
        _closed_object(
            {"proposal": PROPOSAL_SCHEMA, "observation": OBSERVATION_SCHEMA}
        ),
        _closed_object(
            {
                "code": {"type": "string", "minLength": 1},
                "message": {"type": "string", "minLength": 1},
            }
        ),
    ],
}


class DelegationError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def validate_model(model):
    if (
        not isinstance(model, str)
        or not MODEL_TAG_PATTERN.fullmatch(model)
        or model.endswith(":cloud")
    ):
        raise DelegationError("invalid_request", "Supply a local model as name:tag.")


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


def read_json_object(stream, limit):
    raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON document exceeds its byte limit")
    return json_object(raw)


def validate_request(arguments):
    if (
        not isinstance(arguments, dict)
        or arguments.keys() != REQUEST_SCHEMA["properties"].keys()
    ):
        raise DelegationError("invalid_request", "Supply only objective and context.")
    objective, context = arguments["objective"], arguments["context"]
    if (
        not isinstance(objective, str)
        or not objective.strip()
        or len(objective) > OBJECTIVE_LIMIT
    ):
        raise DelegationError(
            "invalid_request",
            f"Supply a nonempty objective up to {OBJECTIVE_LIMIT} characters.",
        )
    if not isinstance(context, str) or len(context) > CONTEXT_LIMIT:
        raise DelegationError(
            "invalid_request",
            f"Supply context as text up to {CONTEXT_LIMIT:,} characters.",
        )
    try:
        if len(objective.encode()) + len(context.encode()) <= INPUT_BYTES:
            return
    except UnicodeError:
        pass
    raise DelegationError(
        "invalid_request",
        f"Objective and context must fit in {INPUT_BYTES:,} UTF-8 bytes.",
    )


def parse_proposal(content):
    try:
        proposal = json_object(content)
    except (TypeError, ValueError, RecursionError) as error:
        raise DelegationError(
            "invalid_response", "Ollama returned an invalid proposal."
        ) from error
    return _validate_proposal(proposal)


def _validate_proposal(proposal):
    try:
        if (
            not isinstance(proposal, dict)
            or proposal.keys() != PROPOSAL_SCHEMA["properties"].keys()
        ):
            raise ValueError("Unexpected proposal fields")
        summary = proposal["summary"]
        if (
            not isinstance(summary, str)
            or not summary.strip()
            or len(summary) > SUMMARY_LIMIT
        ):
            raise ValueError("Invalid summary")
        for key in ("findings", "limitations"):
            items = proposal[key]
            if (
                not isinstance(items, list)
                or len(items) > LIST_LIMIT
                or any(
                    not isinstance(item, str) or len(item) > ITEM_LIMIT
                    for item in items
                )
            ):
                raise ValueError("Invalid proposal list")
        json.dumps(proposal, ensure_ascii=False).encode("utf-8")
    except ValueError as error:
        raise DelegationError(
            "invalid_response", "Ollama returned an invalid proposal."
        ) from error
    return proposal


def validate_result(body, *, failed=False):
    invalid = DelegationError(
        "invalid_response", "Chasqui returned an invalid delegation result."
    )
    if not isinstance(body, dict) or type(failed) is not bool:
        raise invalid
    if failed:
        if body.keys() != {"code", "message"} or not all(
            isinstance(value, str) and value for value in body.values()
        ):
            raise invalid
        raise DelegationError(body["code"], body["message"])
    if body.keys() != {"proposal", "observation"}:
        raise invalid
    observation = body["observation"]
    if (
        not isinstance(observation, dict)
        or observation.keys() != OBSERVATION_SCHEMA["properties"].keys()
        or type(observation["elapsed_ms"]) is not int
        or observation["elapsed_ms"] < 0
        or not all(
            isinstance(observation[key], str) and observation[key]
            for key in ("attempt_id", "model", "ollama_version", "loaded_model_digest")
        )
        or not re.fullmatch(r"[0-9a-f]{32}", observation["attempt_id"])
        or not SHA256_PATTERN.fullmatch(observation["loaded_model_digest"])
    ):
        raise invalid
    _validate_proposal(body["proposal"])
    return body


def sha256_hex(raw):
    return hashlib.sha256(raw).hexdigest()


def request_sha256(arguments):
    """Identify a task by its canonical JSON object, independent of key order."""
    encoded = json.dumps(arguments, sort_keys=True, separators=(",", ":")).encode(
        "ascii"
    )
    return sha256_hex(encoded)
