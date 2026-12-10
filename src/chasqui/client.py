"""Submit one JSON task from stdin to Chasqui's local MCP delegate tool."""

import argparse
import asyncio
import json
import sys
from contextlib import suppress

from chasqui import __version__, contracts, ollama
from chasqui.mcp import MESSAGE_LIMIT

PROTOCOL = "2025-11-25"
CLIENT_TIMEOUT = 130


async def _start_server(digest, model):
    return await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "chasqui.mcp",
        "--model",
        model,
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


async def delegate(arguments, digest, *, model=ollama.MODEL, timeout=CLIENT_TIMEOUT):
    """Return a checked proposal and observation from one local MCP invocation."""
    contracts.validate_request(arguments)
    contracts.validate_model(model)
    if not isinstance(digest, str) or not contracts.SHA256_PATTERN.fullmatch(digest):
        raise contracts.DelegationError(
            "invalid_request",
            "The model digest must be 64 lowercase hexadecimal characters.",
        )
    process = None
    try:
        async with asyncio.timeout(timeout):
            process = await _start_server(digest, model)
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
            body = contracts.validate_result(
                result.get("structuredContent"), failed=result.get("isError", False)
            )
            if body["observation"]["loaded_model_digest"] != digest:
                raise contracts.DelegationError(
                    "invalid_response", "Chasqui reported an unexpected model digest."
                )
            if body["observation"]["model"] != model:
                raise contracts.DelegationError(
                    "invalid_response", "Chasqui reported an unexpected model tag."
                )
            return body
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
    parser.add_argument(
        "--model", default=ollama.MODEL, help="Installed local model name:tag."
    )
    parser.add_argument(
        "--evidence",
        action="store_true",
        help="Emit a task-bound record for chasqui-verify.",
    )
    options = parser.parse_args()
    if not contracts.SHA256_PATTERN.fullmatch(options.model_digest):
        parser.error("--model-digest must be 64 lowercase hexadecimal characters.")
    try:
        raw = sys.stdin.buffer.read(MESSAGE_LIMIT + 1)
        if len(raw) > MESSAGE_LIMIT:
            raise ValueError("Request too large")
        arguments = contracts.json_object(raw)
        result = asyncio.run(
            delegate(arguments, options.model_digest, model=options.model)
        )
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
    if options.evidence:
        result = {
            "schema_version": contracts.VERIFICATION_VERSION,
            "request_sha256": contracts.request_sha256(arguments),
            "result": result,
        }
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
