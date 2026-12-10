# M0 foundation closeout draft

| Item | Evidence observed on 2026-12-10 UTC |
| --- | --- |
| Reviewed baseline | Chasqui `6a52471faa30dd3b3df410e90a21a9245d8d5e8e`, clean at the start of review. GitHub `main` at `efc340ace5e305c9ac8513e51e78dadbd934f78a` had the same tree. |
| Hosted foundation check | `pass` at `6a52471`. The [foundation job log](https://github.com/DRAGGON-Lab/Chasqui/actions/runs/47718082908/job/146299011595) shows the exact checkout, `uv sync --locked`, Python 3.12.16, pytest 9.2.0 with 13 passing tests, and Ruff 0.17.6 lint and format passes. The result covers the baseline tree before [PR #2](https://github.com/DRAGGON-Lab/Chasqui/pull/2) merged. |
| Local locked checks | `pass`. After explicit maintainer approval, `uv sync --locked --no-python-downloads` installed the locked tools in a temporary environment. On macOS arm64 with Python 3.12.16, pytest 9.2.0 passed all 13 tests, Ruff 0.17.6 passed lint and format checks, and `git diff --check` passed. The earlier unapproved download attempt was blocked before execution. |
| Native inference | `pass` for the [M0-04 native readiness check](m0-native-readiness.md) at `6a52471`. The [earlier operator Codex smoke](mcp-smoke.md) at `e7bb826114ecbe1bcbb36b1664847869566d8df9` covers host integration. `git diff --exit-code e7bb826..6a52471 -- src pyproject.toml uv.lock .python-version tests` returned zero. |
| Independent review and acceptance | The maintainer approved proceeding with closeout on 2026-12-10. The GitHub review lists for PRs #1 and #2 were empty when inspected. A designated independent review of the exact candidate and the final maintainer decision are `not_run`. |

## What to review for M0-05

1. Confirm the candidate `6a52471faa30dd3b3df410e90a21a9245d8d5e8e` and the evidence above. The closeout notes and the scope clarifications in [PRODUCT.md](../../PRODUCT.md), [ROADMAP.md](../../ROADMAP.md), and the [foundation backlog](../foundation-tasks.md) are local documentation edits for review.
2. Check the decisions still marked proposed. [ADR-001](../decisions/ADR-001.md) defines the ANDES boundary, [ADR-002](../decisions/ADR-002.md) the first provider, [ADR-003](../decisions/ADR-003.md) the no-tool boundary, [ADR-004](../decisions/ADR-004.md) the private receipt direction, and [ADR-005](../decisions/ADR-005.md) the early MCP exception.
3. Record the designated independent reviewer’s findings, including public-content review. Record the maintainer decision against the exact candidate and selected evidence. [M0-05 criteria](../foundation-tasks.md#m0-05--independent-foundation-closeout-review-l2-dependency-m0-04)

## Gemma candidate check

On 2026-12-10, a separate `chasqui-mcp` subprocess used a process-local model override on baseline `6a52471` to test the already installed `gemma4:26b-mlx`. On macOS 27.2.1 arm64, Ollama 0.40.21 reported cloud features disabled and matched the installed and loaded digest `f0fc7e0ae4947d382989b1f57db3d098a86b87c5b6e9523b9561ba81a2a64879`. Ollama reported MLX, NVFP4, a loaded allocation of 18.33 GB, and an 8,192-token context for the run. The chat took 10.83 s, including 7.61 s model load, 2.11 s prompt evaluation for 74 tokens, and 1.10 s generation for 97 tokens.

The result passed structural validation and correctly identified blue as required. Its findings claimed there were no unspecified color details, while its limitations correctly noted that the shade was unspecified. This single run gives `partial` evidence on the synthetic task. It used an alternate model and a different fixture from M0-04. The tracked Chasqui default remains Qwen.

## Paired-model workflow check

On 2026-12-10, two synthetic workflows completed four local MCP calls at baseline `6a52471`. Each call used a fresh stdio subprocess and the corresponding installed and loaded model digest recorded above or in the [first smoke](mcp-smoke.md). The caller passed the original fixture and the producer's proposal explicitly to the reviewing model. The check used the same process-local Gemma override and waited for the other model to unload before switching.

| Workflow | Result against a reference calculation or rule |
| --- | --- |
| Science, Qwen → Gemma | For 2, 4, and 9 mg/L, Qwen gave a mean of 5.33 mg/L. Gemma corrected it to 5 mg/L, agreed that the 6 mg/L caption was incorrect, and identified the missing uncertainty estimate. All three reviewed findings matched the reference. |
| Engineering, Gemma → Qwen | The target accepted integers 1–10 and the candidate accepted 0–10. Gemma classified 0, 10, and 11 correctly but put the mismatch count in the field for the mismatching input. Qwen then used the candidate rule for 0 and left the mismatch field unresolved. The reviewed output failed the reference check. |

Both handoffs passed MCP and proposal-schema validation. Task correctness was mixed. The cross-checking models saw the preceding proposal. The native readiness check and designated independent review use their own criteria.

## MiMo integration and concurrent requests

On 2026-12-10, a process-local override tested the installed `mimo-v2.6:9b` MLX NVFP4 build on Ollama 0.40.21 at baseline `6a52471`. Ollama reported cloud features disabled and Chasqui verified the installed and loaded digest `0af2fcf0cdba6e967700d7660a35c2ae905be1680d9afb3d377f6e61dbd1dfc0`. A cold engineering smoke returned a schema-valid result in 7.35 s. It classified the three target inputs correctly but missed the disagreement at input 0 and departed from the requested output format.

Three fresh MCP processes then submitted different synthetic boundary checks to the warmed MiMo model. All three returned schema-valid proposals in 4.06 s wall time, and all three chat requests were in flight together for 2.57 s. Ollama listed one loaded model. All 18 accept/reject decisions matched the reference checks, and one of the three proposals included its required batch identifier. The timings establish concurrent requests and successful completion. The number of simultaneous decode slots was unmeasured. This was a caller-side fan-out check with one inference call per Chasqui process.

| Quality dimension | State and rationale |
| --- | --- |
| Functional correctness | `pass` for the checked foundation behavior. Hosted CI, the exact-candidate native smoke, and the wrong-pin control passed. |
| Engineering quality | `partial`. Exact-head hosted checks passed. Independent closeout review and public-content verification remain open. |
| Mathematical correctness | `not_applicable`. The foundation has no mathematical acceptance claim. |
| Scientific validity | `not_applicable`. The foundation has no scientific acceptance claim. |
| Reproducibility | `pass` for the M0 checks. Hosted and local locked checks passed, and the native record identifies the exact source, fixture, model, and runtime. |
| Human understanding | `not_run`. The maintainer's assessment is pending. |

M0 remains open. The maintainer designates the independent reviewer and records acceptance after the remaining evidence is available. MCP SDK evaluation and the paired science and engineering pilot follow that gate.
