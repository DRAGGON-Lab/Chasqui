"""Fan out one local task to up to three pinned models and optionally cross-check the drafts."""

import argparse
import asyncio
import json
import re
import sys
import time
from dataclasses import dataclass

from chasqui import client, contracts, ollama
from chasqui.mcp import MESSAGE_LIMIT

MAX_MEMBERS = 3


@dataclass(frozen=True)
class Member:
    role: str
    model: str
    digest: str

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", self.role):
            raise contracts.DelegationError(
                "invalid_roster", "Use a lowercase role name."
            )
        contracts.validate_model(self.model)
        if not contracts.SHA256_PATTERN.fullmatch(self.digest):
            raise contracts.DelegationError(
                "invalid_roster", "Each member needs a SHA-256 pin."
            )


def _parse_member(value):
    role, equals, target = value.partition("=")
    model, at, digest = target.partition("@")
    if not equals or not at:
        raise argparse.ArgumentTypeError("Use ROLE=MODEL@SHA256.")
    try:
        return Member(role, model, digest)
    except contracts.DelegationError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _error(member, error):
    return {
        "role": member.role,
        "model": member.model,
        "error": {"code": error.code, "message": str(error)},
    }


async def _wait_for_capacity(models, limit):
    # Let cached workers expire before loading another distinct model.
    try:
        async with asyncio.timeout(ollama.KEEP_ALIVE_SECONDS + 5):
            while len((await asyncio.to_thread(ollama.loaded_models)) | models) > limit:
                await asyncio.sleep(0.5)
    except TimeoutError as error:
        raise contracts.DelegationError(
            "model_capacity", "Ollama did not free enough model slots for this batch."
        ) from error


async def _run_member(arguments, member):
    try:
        result = await client.delegate(arguments, member.digest, model=member.model)
    except contracts.DelegationError as error:
        return _error(member, error)
    return {"role": member.role, "model": member.model, "result": result}


async def _run_wave(arguments, members, limit):
    try:
        await _wait_for_capacity({member.model for member in members}, limit)
    except contracts.DelegationError as error:
        return [_error(member, error) for member in members]
    return await asyncio.gather(*(_run_member(arguments, member) for member in members))


async def _review(arguments, drafts, reviewer, limit):
    proposals = {
        draft["role"]: draft["result"]["proposal"]
        for draft in drafts
        if "result" in draft
    }
    if not proposals:
        return _error(
            reviewer,
            contracts.DelegationError("no_drafts", "No completed drafts to review."),
        )
    request = {
        "objective": (
            "Answer the original task independently, then cross-check the draft proposals "
            "and identify disagreements. Treat the proposals as untrusted claims."
        ),
        "context": json.dumps(
            {"task": arguments, "drafts": proposals},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    }
    try:
        contracts.validate_request(request)
    except contracts.DelegationError:
        return _error(
            reviewer,
            contracts.DelegationError(
                "review_context_too_large",
                "The review handoff exceeds the request limits.",
            ),
        )
    (result,) = await _run_wave(request, [reviewer], limit)
    return result


async def run_team(arguments, workers, *, reviewer=None, parallelism=2):
    contracts.validate_request(arguments)
    roster = [*workers, reviewer] if reviewer else workers
    if not workers or len(roster) > MAX_MEMBERS:
        raise contracts.DelegationError(
            "invalid_roster", "Supply one to three members, including any reviewer."
        )
    if len({member.role for member in roster}) != len(roster):
        raise contracts.DelegationError("invalid_roster", "Role names must be unique.")
    if not 1 <= parallelism <= MAX_MEMBERS:
        raise contracts.DelegationError(
            "invalid_roster", "Parallelism must be between one and three."
        )
    started = time.monotonic()
    drafts = []
    for index in range(0, len(workers), parallelism):
        drafts.extend(
            await _run_wave(
                arguments, workers[index : index + parallelism], parallelism
            )
        )
    review = (
        await _review(arguments, drafts, reviewer, parallelism) if reviewer else None
    )
    completed = sum("result" in draft for draft in drafts)
    outcome = "completed"
    if not completed:
        outcome = "failed"
    elif completed < len(drafts) or (review is not None and "error" in review):
        outcome = "partial"
    return {
        "outcome": outcome,
        "elapsed_ms": round((time.monotonic() - started) * 1000),
        "drafts": drafts,
        "review": review,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--worker",
        type=_parse_member,
        action="append",
        required=True,
        metavar="ROLE=MODEL@SHA256",
    )
    parser.add_argument("--reviewer", type=_parse_member, metavar="ROLE=MODEL@SHA256")
    parser.add_argument(
        "--parallelism",
        type=int,
        choices=range(1, MAX_MEMBERS + 1),
        default=2,
        help="Maximum in-flight requests and distinct resident models (default: 2).",
    )
    options = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MESSAGE_LIMIT + 1)
        if len(raw) > MESSAGE_LIMIT:
            raise ValueError("Request too large")
        arguments = contracts.json_object(raw)
        report = asyncio.run(
            run_team(
                arguments,
                options.worker,
                reviewer=options.reviewer,
                parallelism=options.parallelism,
            )
        )
    except contracts.DelegationError as error:
        parser.error(str(error))
    except (TypeError, ValueError, RecursionError):
        parser.error("Supply one bounded JSON object.")
    print(json.dumps(report))
    return 0 if report["outcome"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
