# Chasqui

Local models for science and engineering.

Chasqui is a project to build a local-first, model-agnostic agent execution runtime. It complements [ANDES](https://github.com/DRAGGON-Lab/ANDES), which defines governance, authority, task contracts and evidence. Chasqui will provide bounded local inference first, with controlled execution planned for a later milestone.

**Status:** M0 documentation candidate. No runtime, installed package, agent, tool execution or MCP integration is implemented yet.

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

## Local development

Clone into a development directory:

```sh
git clone https://github.com/DRAGGON-Lab/Chasqui.git
cd Chasqui
git status --short
```

Target: Python 3.12+, uv and native Ollama on macOS ARM64. Docker Compose is deliberately not required; native inference preserves access to Apple Silicon acceleration. Containerized tool execution is a future design decision.

For M0-04, the operator must confirm that the Ollama CLI targets the intended local service and that cloud features are disabled before running the service queries below.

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
