import asyncio
import json
import subprocess
import sys

import pytest

REQUEST = {"objective": "Extract the required color.", "context": "Use blue."}


def test_cli_refuses_duplicate_roles():
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "chasqui.team",
            "--worker",
            "draft=qwen3.6:35b-mlx@" + "a" * 64,
            "--reviewer",
            "draft=gemma4:26b-mlx@" + "b" * 64,
        ],
        input=json.dumps(REQUEST),
        text=True,
        capture_output=True,
        check=False,
        timeout=5,
    )

    assert run.returncode == 2
    assert "Role names must be unique" in run.stderr


@pytest.mark.parametrize("draft_failure", [False, True])
def test_drafts_overlap_and_reviewer_sees_only_completed_proposals(
    monkeypatch, draft_failure
):
    from chasqui import client, contracts, team

    async def check():
        both_started = asyncio.Event()
        active = set()
        started = []
        models = ("qwen3.6:35b-mlx", "mimo-v2.6:9b", "gemma4:26b-mlx")
        roles = ("draft-a", "draft-b", "review")
        members = [
            team.Member(role, model, pin * 64)
            for role, model, pin in zip(roles, models, "abc", strict=True)
        ]

        async def delegate(arguments, digest, *, model):
            started.append((model, digest))
            if model == models[2]:
                assert not active
                handoff = json.loads(arguments["context"])
                assert handoff["task"] == REQUEST
                expected_roles = (
                    ["draft-a"] if draft_failure else ["draft-a", "draft-b"]
                )
                assert list(handoff["drafts"]) == expected_roles
            else:
                assert arguments == REQUEST
                active.add(model)
                if len(active) == 2:
                    both_started.set()
                await asyncio.wait_for(both_started.wait(), timeout=1)
                active.remove(model)
                if draft_failure and model == models[1]:
                    raise contracts.DelegationError(
                        "model_unavailable", "Synthetic failure."
                    )
            return {
                "proposal": {
                    "summary": "Color",
                    "findings": ["Blue"],
                    "limitations": [],
                }
            }

        async def capacity(models_to_load, limit):
            assert limit == 2
            expected_models = {models[2]} if started else set(models[:2])
            assert models_to_load == expected_models

        monkeypatch.setattr(client, "delegate", delegate)
        monkeypatch.setattr(team, "_wait_for_capacity", capacity)
        report = await team.run_team(
            REQUEST, members[:2], reviewer=members[2], parallelism=2
        )
        assert report["outcome"] == ("partial" if draft_failure else "completed")
        assert [item["role"] for item in report["drafts"]] == list(roles[:2])
        assert report["review"]["role"] == "review"
        assert set(started) == {(member.model, member.digest) for member in members}
        if draft_failure:
            assert report["drafts"][1]["error"]["code"] == "model_unavailable"

    asyncio.run(check())


def test_wait_for_capacity_checks_cached_models_before_switching(monkeypatch):
    from chasqui import ollama, team

    loaded = iter([{"draft-a", "draft-b"}, {"draft-b"}])
    wakeups = []

    async def sleep(seconds):
        wakeups.append(seconds)

    monkeypatch.setattr(ollama, "loaded_models", lambda: next(loaded))
    monkeypatch.setattr(team.asyncio, "sleep", sleep)
    asyncio.run(team._wait_for_capacity({"review"}, 2))
    assert len(wakeups) == 1


def test_oversized_review_handoff_returns_partial_without_another_call(monkeypatch):
    from chasqui import client, team

    calls = []

    async def capacity(_models, _limit):
        pass

    async def delegate(arguments, digest, *, model):
        calls.append(model)
        return {
            "proposal": {
                "summary": "x" * 1024,
                "findings": ["x" * 512] * 8,
                "limitations": [],
            }
        }

    monkeypatch.setattr(team, "_wait_for_capacity", capacity)
    monkeypatch.setattr(client, "delegate", delegate)
    draft = team.Member("draft", "qwen3.6:35b-mlx", "a" * 64)
    review = team.Member("review", "gemma4:26b-mlx", "b" * 64)
    report = asyncio.run(team.run_team(REQUEST, [draft], reviewer=review))
    assert calls == [draft.model]
    assert report["outcome"] == "partial"
    assert report["review"]["error"]["code"] == "review_context_too_large"
