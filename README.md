# Chasqui

Local models for science and engineering.

Chasqui is a project to build a local-first, model-agnostic agent execution runtime. It complements [ANDES](https://github.com/DRAGGON-Lab/ANDES), which defines governance, authority, task contracts and evidence. Chasqui will provide bounded local inference first, with controlled execution planned for a later milestone.

**Status:** The M0 foundation package exposes the installed version as `chasqui.__version__`. Inference and agent execution are planned.

## Planned first Goldfish

An operator will supply a bounded task and explicit context. One stateless Goldfish will invoke a local Ollama model, validate the structured output and return a proposal and producer receipt. A human or external Elephant (initially OpenAI/Codex) will evaluate the result and determine whether it is correct and ready for acceptance.

```mermaid
flowchart LR
  H[Human or Elephant] --> T[Bounded request]
  T --> C[Chasqui Goldfish]
  C --> O[Local Ollama]
  O --> C
  C --> R[Proposal and receipt]
  R --> H
  A[ANDES governance] -.-> T
  A -.-> H
```

## Repository guide

- [PRODUCT.md](PRODUCT.md): scope and success criteria.
- [ARCHITECTURE.md](ARCHITECTURE.md): proposed implementation.
- [AGENTS.md](AGENTS.md) and [AGENT.md](AGENT.md): agent orientation and development rules.
- [ROADMAP.md](ROADMAP.md): XP + Kanban milestones.
- [Governance](docs/governance.md): pinned ANDES sources and authority.
- [ADRs](docs/decisions/): proposed architectural decisions.
- [Foundation tasks](docs/foundation-tasks.md): ordered, Codex-ready work.
- [Contributing](CONTRIBUTING.md): local checks, CI and public-content review.

## Local development

Use Python 3.12 and uv 0.13.10. The package uses uv's build backend because it supports the standard `src` layout and is bundled with this version of uv. The package has no runtime dependencies. The development group provides pytest and Ruff. The package was built and tested locally with Python 3.12.16.

```sh
git clone https://github.com/DRAGGON-Lab/Chasqui.git
cd Chasqui
uv sync --locked --no-dev
uv run --locked --no-dev python -c "import chasqui; print(chasqui.__version__)"
```

Install development tools and run the checks:

```sh
uv sync --locked
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
git diff --check
```

Fetching the development dependencies may require network access. With the locked artifacts already in uv's cache, set `UV_OFFLINE=1` to run setup and checks offline. The smoke test uses Python package metadata and runs without Ollama, network access or API credentials. Keep credentials, model weights, private inputs, receipts, logs and telemetry outside the checkout. Ignore rules provide a second layer of protection.

## Future native inference

For M0-04, the operator must confirm that the Ollama CLI targets the intended local service and that cloud features are disabled before running the service queries below.

```sh
ollama --version
ollama list
ollama show qwen3.6:35b-mlx
ollama ps
```

The first model candidate is [Qwen3.6 35B MLX](https://ollama.com/library/qwen3.6:35b-mlx). Installation or download requires operator approval; no CI job downloads a model. Model availability, digest, local-only behavior and hardware performance need native verification.

Start with AGENTS.md. ChatGPT plans and reviews intent; Codex implements approved bounded tasks; independent reviewers verify; the maintainer accepts consequential changes.

See [LICENSE](LICENSE). Models and imported components retain their own terms.
