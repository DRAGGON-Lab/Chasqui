# Contributing to Chasqui

Use the next authorized task in the [foundation backlog](docs/foundation-tasks.md). Keep one implementation item active at a time. Agree on the scope, acceptance criteria, and source revision before changing files. For L2 and L3 work, record an independent review of the exact candidate and wait for maintainer acceptance. [ANDES governance baseline](docs/governance.md)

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

The workflow checks the exact PR head and checks whitespace against its merge base with the target branch. The job can fetch locked dependencies during setup. The package smoke test, lint and format checks use no live services. Checkout removes its Git credentials before later steps run, and the job has read access to repository contents. Hosted results apply to the recorded commit and runner. Native Ollama readiness has its own evidence in M0-04.

## Review public content before submission

Inspect the full diff and added files before submitting a PR. Include only public-safe code, documentation and synthetic fixtures. Keep credentials, private research inputs and receipts, logs, raw model conversations, machine-specific personal paths, model weights, and protected evaluation material outside Git, issues and CI. Report sensitive findings through a private channel agreed with the maintainer. Keep public evidence to cleared summaries and approved artifact links.

Public-content review is manual. A maintainer with existing access to the pinned ANDES scanner may use it offline as a supplemental pattern check. Its output reports locations and detector types, and its coverage is limited to supported patterns and scanned files. Automated scanner integration has a separate backlog item. [Pinned ANDES scanner policy](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/development-workflow.md#secret-scan-policy-and-limits)

## Prepare the review

Use the repository templates to record the task, exact revision, commands and observed outcomes, review evidence, omissions and remaining risks. Keep the issue or PR focused on the task's acceptance criteria. Settings changes, publication and merges need separate maintainer authority.
