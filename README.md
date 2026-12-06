# Chasqui

Local models for science and engineering.

Chasqui is a local-first, model-agnostic agent execution runtime. It complements [ANDES](https://github.com/DRAGGON-Lab/ANDES), which defines governance, authority, task contracts and evidence. Chasqui provides bounded local inference and, eventually, controlled execution.

**Status:** M0 documentation candidate. No runtime, installed package, agent, tool execution or MCP integration is implemented yet.

## First Goldfish

An operator supplies a bounded task and explicit context. One stateless Goldfish invokes a local Ollama model, validates the structured output and returns a proposal and producer receipt. A human or external Elephant (initially OpenAI/Codex) evaluates the result. A valid response is not proof of correctness or task acceptance.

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

## Local development

Clone into a development directory:

```sh
git clone https://github.com/DRAGGON-Lab/Chasqui.git
cd Chasqui
git status --short
```

Target: Python 3.12+, uv and native Ollama on macOS ARM64. Docker Compose is deliberately not required; native inference preserves access to Apple Silicon acceleration. Containerized tool execution is a future design decision.

Operator-only readiness checks:

```sh
ollama --version
ollama list
ollama show qwen3.6:35b-mlx
ollama ps
```

The first model candidate is [Qwen3.6 35B MLX](https://ollama.com/library/qwen3.6:35b-mlx). Installation or download requires operator approval; no CI job downloads a model. Model availability, digest, local-only behavior and hardware performance need native verification.

After the M0 packaging and CI tasks land, intended checks are `uv sync --locked`, `uv run --locked pytest`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and `git diff --check`. These are planned commands, not completed checks.

Start with AGENTS.md. ChatGPT plans and reviews intent; Codex implements approved bounded tasks; independent reviewers verify; the maintainer accepts consequential changes.

See [LICENSE](LICENSE). Models and imported components retain their own terms.
