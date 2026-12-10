"""Submit one JSON task from stdin to Chasqui's local MCP delegate tool."""

import argparse
import asyncio
import json
import re
import sys
from contextlib import suppress

from chasqui import __version__, contracts
from chasqui.mcp import MESSAGE_LIMIT

PROTOCOL = "2025-11-25"
CLIENT_TIMEOUT = 130
_DIGEST = re.compile(r"[0-9a-f]{64}")


async def _start_server(digest):
    return await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "chasqui.mcp",
        "--model-digest",
        digest,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        limit=MESSAGE_LIMIT,
    )


async def _send(process, method, params, identifier=None):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if identifier is not None:
        message["id"] = identifier
    process.stdin.write(json.dumps(message).encode("ascii") + b"\n")
    await process.stdin.drain()


async def _request(process, identifier, method, params):
    await _send(process, method, params, identifier)
    try:
        line = await process.stdout.readline()
        if len(line) > MESSAGE_LIMIT or not line.endswith(b"\n"):
            raise ValueError("Missing or oversized MCP response")
        reply = contracts.json_object(line)
        if (
            reply.get("jsonrpc") != "2.0"
            or type(reply.get("id")) is not int
            or reply["id"] != identifier
            or "error" in reply
            or not isinstance(reply.get("result"), dict)
        ):
            raise ValueError("Unexpected MCP response")
    except (ValueError, TypeError, RecursionError) as error:
        raise contracts.DelegationError(
            "mcp_protocol_error", f"Chasqui returned an invalid response to {method}."
        ) from error
    return reply["result"]


def _validate_tool(listed):
    tools = listed.get("tools")
    if not isinstance(tools, list) or not any(
        isinstance(tool, dict)
        and tool.get("name") == "delegate"
        and tool.get("inputSchema") == contracts.REQUEST_SCHEMA
        and tool.get("outputSchema") == contracts.RESULT_SCHEMA
        for tool in tools
    ):
        raise contracts.DelegationError(
            "mcp_protocol_error",
            "Chasqui did not advertise the expected delegate contract.",
        )


def _validate_result(result, digest):
    body = result.get("structuredContent")
    failed = result.get("isError", False)
    invalid = contracts.DelegationError(
        "invalid_response", "Chasqui returned an invalid delegation result."
    )
    if not isinstance(body, dict) or type(failed) is not bool:
        raise invalid
    if failed:
        if body.keys() != {"code", "message"} or not all(
            isinstance(value, str) and value for value in body.values()
        ):
            raise invalid
        raise contracts.DelegationError(body["code"], body["message"])
    if body.keys() != {"proposal", "observation"}:
        raise invalid
    observation = body["observation"]
    if (
        not isinstance(observation, dict)
        or observation.keys() != contracts.OBSERVATION_SCHEMA["properties"].keys()
        or observation["loaded_model_digest"] != digest
        or type(observation["elapsed_ms"]) is not int
        or observation["elapsed_ms"] < 0
        or not all(
            isinstance(observation[key], str) and observation[key]
            for key in ("attempt_id", "model", "ollama_version")
        )
        or not re.fullmatch(r"[0-9a-f]{32}", observation["attempt_id"])
    ):
        raise invalid
    contracts.parse_proposal(json.dumps(body["proposal"]))
    return body


async def delegate(arguments, digest, *, timeout=CLIENT_TIMEOUT):
    """Return a checked proposal and observation from one local MCP invocation."""
    contracts.validate_request(arguments)
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise contracts.DelegationError(
            "invalid_request",
            "The model digest must be 64 lowercase hexadecimal characters.",
        )
    process = None
    try:
        async with asyncio.timeout(timeout):
            process = await _start_server(digest)
            initialized = await _request(
                process,
                1,
                "initialize",
                {
                    "protocolVersion": PROTOCOL,
                    "clientInfo": {"name": "chasqui-delegate", "version": __version__},
                    "capabilities": {},
                },
            )
            if initialized.get("protocolVersion") != PROTOCOL:
                raise contracts.DelegationError(
                    "mcp_protocol_error",
                    "Chasqui did not negotiate the expected MCP version.",
                )
            await _send(process, "notifications/initialized", {})
            _validate_tool(await _request(process, 2, "tools/list", {}))
            result = await _request(
                process, 3, "tools/call", {"name": "delegate", "arguments": arguments}
            )
            process.stdin.close()
            if await process.stdout.read(1) or await process.wait() != 0:
                raise contracts.DelegationError(
                    "mcp_protocol_error",
                    "The local MCP server did not shut down cleanly.",
                )
            return _validate_result(result, digest)
    except TimeoutError as error:
        raise contracts.DelegationError(
            "timeout", "The local MCP delegation exceeded its deadline."
        ) from error
    except OSError as error:
        raise contracts.DelegationError(
            "unavailable", "The client could not communicate with the local MCP server."
        ) from error
    finally:
        if process is not None and process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.communicate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model-digest", required=True, help="Expected installed model SHA-256."
    )
    options = parser.parse_args()
    if not _DIGEST.fullmatch(options.model_digest):
        parser.error("--model-digest must be 64 lowercase hexadecimal characters.")
    try:
        raw = sys.stdin.buffer.read(MESSAGE_LIMIT + 1)
        if len(raw) > MESSAGE_LIMIT:
            raise ValueError("Request too large")
        arguments = contracts.json_object(raw)
        result = asyncio.run(delegate(arguments, options.model_digest))
    except (TypeError, ValueError, RecursionError):
        print(
            json.dumps(
                {
                    "code": "invalid_request",
                    "message": "Supply one bounded JSON object.",
                }
            )
        )
        return 1
    except contracts.DelegationError as error:
        print(json.dumps({"code": error.code, "message": str(error)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
