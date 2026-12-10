# Chasqui

Chasqui runs digest-pinned local models for bounded science and engineering tasks. It supports one-shot delegation over stdio MCP, local model teams, offline verification, and an ANDES evidence adapter.

## Run a local task

Install with `uv sync --locked --no-dev`. Run the supported Ollama server on loopback with cloud features disabled. Use the installed model's full digest from `/api/tags`. The [Ollama adapter](src/chasqui/ollama.py) defines the supported server version and checks model identity before and after inference.

```sh
curl --noproxy '*' -fsS http://127.0.0.1:11434/api/tags
printf '%s\n' '{"objective":"Extract the requirement.","context":"The widget must be blue."}' \
  | .venv/bin/chasqui-delegate --model-digest "$MODEL_DIGEST"
```

For Codex, register the same local MCP server. Use interactive approval for `delegate` and allow at least 130 seconds for the call.

```sh
codex mcp add chasqui -- "$PWD/.venv/bin/chasqui-mcp" --model-digest "$MODEL_DIGEST"
```

Run `--help` on an installed command for its options and input format. [Command entry points](pyproject.toml#L15)

| Command | Purpose |
| --- | --- |
| `chasqui-mcp` | Serve the `delegate` tool over stdio |
| `chasqui-delegate` | Submit one task and return a proposal and observation |
| `chasqui-team` | Run pinned model workers and optionally cross-check their drafts |
| `chasqui-verify` | Check recorded findings against separate reviewer criteria |
| `chasqui-andes` | Map a replayed check to ANDES evidence and verify it |
| `chasqui-evaluate` | Compare pinned paired trials against protected fixtures |

Keep private inputs and artifacts outside the repository and hosted sessions. The operator owns task approval, evidence selection, and acceptance. Models receive bounded text and return proposals.

[Contributing](CONTRIBUTING.md) · [Governance](docs/governance.md) · [Roadmap](ROADMAP.md) · [License](LICENSE)
