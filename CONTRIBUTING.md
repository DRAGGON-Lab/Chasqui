# Contributing to Chasqui

Follow the [repository instructions](AGENTS.md) and the approved task.

## Run the checks

Use Python 3.12.16 and uv 0.13.10 to match the [Foundation workflow](.github/workflows/foundation.yml).

```sh
uv sync --locked
UV_OFFLINE=1 uv run --locked pytest
UV_OFFLINE=1 uv run --locked ruff check .
UV_OFFLINE=1 uv run --locked ruff format --check .
git diff --check
```

Check the committed contribution too. For a PR targeting `main`, run `git diff --check origin/main...HEAD` with a current local base ref.

CI checks the exact PR head. Dependency setup may fetch locked packages. Tests, lint and formatting run offline. Record native Ollama checks separately.

## Review public content before submission

Inspect the full diff and added files before submitting a PR. Include only public-safe code, documentation and synthetic fixtures. Keep credentials, private research inputs and receipts, logs, raw model conversations, machine-specific personal paths, model weights, and protected evaluation material outside Git, issues and CI. Report sensitive findings through a private channel agreed with the maintainer. Keep public evidence to cleared summaries and approved artifact links.

Review public content manually. The pinned ANDES scanner can supplement that review when available locally. [Scanner policy](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/development-workflow.md#secret-scan-policy-and-limits)

## Prepare the review

Use the repository templates to record the task, exact revision, commands and observed outcomes, review evidence, omissions and remaining risks. Keep the issue or PR focused on the task's acceptance criteria. Settings changes, publication and merges need separate maintainer authority.
