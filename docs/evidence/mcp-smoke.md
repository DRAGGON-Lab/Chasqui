# First live Codex–Chasqui MCP smoke test

| Item | Observed value |
| --- | --- |
| Chasqui revision used for the smoke | `e7bb826114ecbe1bcbb36b1664847869566d8df9` |
| Date and environment | 2026-12-06, macOS 27.2.1 on Apple Silicon |
| Transport and tool | Local MCP stdio, `delegate` |
| Ollama server accepted by Chasqui | 0.40.21 |
| Selected installed model | `qwen3.6:35b-mlx` |
| Model pin | `4a5e082f2bd34ad799f0924d3ab5af135cf2445a17a42f34b1dfa706aa81f1cb` |

The maintainer ran Codex as the Elephant and asked it to call Chasqui once with a synthetic specification requiring a blue widget. Codex reported that the Goldfish returned a proposal and independently checked the requirement against the supplied sentence. It confirmed the mandatory color and the absence of a specified shade.

The local Ollama log corroborates the run. At 23:20:31 UTC the status, version, and installed-model queries returned HTTP 200. The chat request returned HTTP 200 at 23:20:45 UTC after **13.82 seconds**. The loaded-model query then returned HTTP 200. Chasqui requires the server's cloud-disabled flag, an installed digest match, a validated proposal, and a loaded digest match before returning success.

Earlier attempts stopped before inference. One found that the service had cloud features enabled. Another used the legacy manifest digest and failed the installed-model check. The maintainer disabled Ollama cloud features and retried with the v2 manifest digest served for the selected tag. [Ollama v2 manifest lookup](https://github.com/ollama/ollama/blob/v0.40.21/manifest/paths.go#L110-L140)

This is evidence for one synthetic delegation. Latency is the server's elapsed time for one chat request. Per-stage compute timings, throughput, repeatability across tasks, coding-agent tool use, and formal M0 closeout remain unassessed. The recorded source revision is the one used for inference. This note retains the operator report and selected log metadata.
