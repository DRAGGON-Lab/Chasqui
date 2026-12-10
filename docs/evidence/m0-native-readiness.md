# M0-04 native readiness and Qwen smoke

| Item | Observed value |
| --- | --- |
| UTC start | `2026-12-10T08:17:16Z` |
| Candidate | `6a52471faa30dd3b3df410e90a21a9245d8d5e8e`. Source, tests, packaging, and lock matched this commit. The working tree also had closeout documentation edits. |
| Host and runtime | macOS 27.2.1, Apple Silicon arm64, Python 3.12.16, Ollama client and server 0.40.21. |
| Locality | The listener was `127.0.0.1:11434` and Ollama reported `cloud.disabled: true`. The chat reported `qwen3.6:35b-mlx:local`. |
| Model identity | `qwen3.6:35b-mlx`, MLX, NVFP4. The installed and loaded digests matched the existing pin `4a5e082f2bd34ad799f0924d3ab5af135cf2445a17a42f34b1dfa706aa81f1cb`. |
| Loaded allocation | Ollama reported `23,230,335,566` bytes for both `size` and `size_vram`, with an 8,192-token context. The model appeared in `ollama ps`. |
| Timings and counts | Chasqui elapsed 7.248 s. Ollama chat 7.228 s, load 4.608 s, prompt evaluation 0.817 s for 141 tokens, generation 1.314 s for 209 tokens. |

The local preflight checked the listener with `lsof -nP -iTCP:11434 -sTCP:LISTEN -Fn`, then ran `ollama --version`, `ollama list`, and `ollama show qwen3.6:35b-mlx` with `OLLAMA_HOST=127.0.0.1:11434`. Loopback `/api/status`, `/api/version`, and `/api/tags` verified the cloud flag, server version, and full installed digest. The subprocess used the normal `chasqui.mcp.main()` stdio entry point. A temporary wrapper observed request routes and timing fields while passing each request through the original transport.

- **Wrong-pin control passed.** A syntactically valid all-zero digest returned `model_identity_mismatch` after `/api/status`, `/api/version`, and `/api/tags`. The control issued no `/api/chat` call. The checked-in [missing-model test](../../tests/test_mcp.py) covers the absent-tag branch with a mocked transport.
- **Native inference passed.** The MCP client negotiated `2025-11-25` and called `delegate` once with the pinned digest. The adapter verified the service and installed identity, made one chat call, and verified the loaded identity via `/api/ps`. An additional `ollama ps` call confirmed the loaded tag.
- **Fixture inspection passed for all six inputs.** The synthetic validator accepts nonempty strings made only of uppercase `A`, `C`, `G`, and `T`. The proposal marked `ACGT` and `A` valid and `ACNT`, `acgt`, `A C`, and the empty string invalid. Its limitations unnecessarily qualified ambiguity symbols other than `N`, although the stated acceptance rule excludes all characters outside the alphabet. The proposal was inspected as text.

An earlier invocation reached preflight and the wrong-pin rejection. Its inference result was unavailable when the command session closed, so only the repeat run above is credited. This evidence covers the M0-04 native fixture through stdio. The [operator’s Codex smoke](mcp-smoke.md) remains separate historical evidence of host integration.
