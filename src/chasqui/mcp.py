"""Expose one Chasqui delegation tool over MCP stdio."""

import argparse
import json
import signal
import sys

from chasqui import __version__, contracts, ollama

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
TEXT_ONLY_VERSION = "2025-03-26"
MESSAGE_LIMIT = 64 * 1024
TOOL = {
    "name": "delegate",
    "description": "Ask one local Goldfish for a proposal using only the supplied task text.",
    "inputSchema": contracts.REQUEST_SCHEMA,
}


def _reply(identifier, *, result=None, error=None):
    response = {"jsonrpc": "2.0", "id": identifier}
    if error is None:
        response["result"] = result
    else:
        code, message = error
        response["error"] = {"code": code, "message": message}
    print(json.dumps(response, allow_nan=False), flush=True)


def _call(arguments, digest, version, model):
    try:
        signal.setitimer(signal.ITIMER_REAL, ollama.TIMEOUT)
        body = ollama.delegate(arguments, digest, model=model)
        failed = False
    except contracts.DelegationError as error:
        body = {"code": error.code, "message": str(error)}
        failed = True
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    result = {
        "content": [{"type": "text", "text": json.dumps(body)}],
        "isError": failed,
    }
    if version != TEXT_ONLY_VERSION:
        result["structuredContent"] = body
    return result


def _serve(digest, model):
    version = None
    ready = False
    while raw := sys.stdin.buffer.readline(MESSAGE_LIMIT + 1):
        if len(raw) > MESSAGE_LIMIT:
            _reply(None, error=(-32600, "Message too large."))
            return
        try:
            request = contracts.json_object(raw)
        except TypeError:
            _reply(None, error=(-32600, "Invalid JSON-RPC request."))
            continue
        except (ValueError, RecursionError):
            _reply(None, error=(-32700, "Invalid JSON-RPC message."))
            continue

        identifier = request.get("id")
        method = request.get("method")
        params = request.get("params", {})
        notification = "id" not in request
        if (
            request.get("jsonrpc") != "2.0"
            or not isinstance(method, str)
            or not isinstance(params, dict)
            or (not notification and type(identifier) not in (str, int))
        ):
            _reply(None, error=(-32600, "Invalid JSON-RPC request."))
            continue
        if notification:
            if method == "notifications/initialized" and version is not None:
                ready = True
            continue
        if method == "initialize" and version is None:
            requested = params.get("protocolVersion")
            if (
                not isinstance(requested, str)
                or not isinstance(params.get("clientInfo"), dict)
                or not isinstance(params.get("capabilities"), dict)
            ):
                _reply(identifier, error=(-32602, "Invalid initialization parameters."))
                continue
            version = (
                requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
            )
            _reply(
                identifier,
                result={
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "chasqui", "version": __version__},
                },
            )
        elif method == "ping":
            _reply(identifier, result={})
        elif not ready:
            _reply(identifier, error=(-32002, "Initialize the MCP session first."))
        elif method == "tools/list":
            tool = TOOL
            if version != TEXT_ONLY_VERSION:
                tool = {**TOOL, "outputSchema": contracts.RESULT_SCHEMA}
            _reply(identifier, result={"tools": [tool]})
        elif method == "tools/call":
            if params.get("name") != TOOL["name"]:
                _reply(identifier, error=(-32602, "Unknown tool."))
            else:
                _reply(
                    identifier,
                    result=_call(params.get("arguments"), digest, version, model),
                )
        else:
            _reply(identifier, error=(-32601, "Method not supported."))


def _deadline_expired(_signum, _frame):
    raise contracts.DelegationError("timeout", "The Ollama request timed out.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model-digest", required=True, help="Expected installed model SHA-256."
    )
    parser.add_argument(
        "--model",
        default=ollama.MODEL,
        help=f"Installed local model name:tag (default: {ollama.MODEL}).",
    )
    options = parser.parse_args()
    if not contracts.SHA256_PATTERN.fullmatch(options.model_digest):
        parser.error("--model-digest must be 64 lowercase hexadecimal characters.")
    try:
        contracts.validate_model(options.model)
    except contracts.DelegationError as error:
        parser.error(str(error))
    if not hasattr(signal, "setitimer"):
        parser.error("The MCP server requires POSIX interval timers.")
    signal.signal(signal.SIGALRM, _deadline_expired)
    _serve(options.model_digest, options.model)


if __name__ == "__main__":
    main()
