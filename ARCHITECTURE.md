# Chasqui architecture

**Status:** proposed M0 baseline, not an implementation claim. Consult [PRODUCT.md](PRODUCT.md), [governance](docs/governance.md) and the ADRs.

## Boundaries

ANDES owns workflow definitions, authorization, protected criteria, evidence verification and handoff. Chasqui owns local inference adapters, bounded request execution, runtime error handling and producer-side receipts. Ollama owns inference and model hosting. The external Elephant prepares tasks and evaluates outputs; no OpenAI SDK or credentials are needed for M1. The operator owns grants, private inputs and acceptance. ANDES Observatory owns workflow analytics; Chasqui will not build a competing dashboard or archive.

```mermaid
flowchart TD
    A[Operator request] --> B[CLI and validation]
    B --> C[Single stateless Goldfish]
    C --> D[ModelProvider protocol]
    D --> E[Ollama adapter]
    E --> F[Native local Ollama]
    F --> E
    E --> C
    C --> G[Independent structural validation]
    G --> H[Proposal and producer receipt]
    H --> I[Operator or independent reviewer]
    J[ANDES authority] -.-> A
    J -.-> I
```

## Planned modules

| Module | Purpose |
| --- | --- |
| src/chasqui/cli.py | One-shot run and readiness diagnostics |
| src/chasqui/contracts.py | Strict versioned local request, proposal, receipt |
| src/chasqui/config.py | Explicit operator configuration and limits |
| src/chasqui/providers/base.py | Small Python protocol for a single inference call |
| src/chasqui/providers/ollama.py | Local chat transport and observed metadata |
| src/chasqui/agent.py | Stateless per-request worker and outcome classification |
| src/chasqui/receipts.py | Private, non-overwriting receipt persistence |
| tests/ | Offline fake-provider/transport tests and optional native smoke |
| examples/ | Synthetic public inputs only |

Introduce a module when it has a caller; no general agent hierarchy, service, GUI, database, queue or runtime plugin discovery.

## Interfaces

M1 local request v0.1 includes schema version, unique task ID, objective and bounded explicit context. The operator selects a verified model identity and configuration. One supported response shape: summary, findings (list of strings), limitations (list of strings). Reject unknown keys, invalid types and excessive lengths. The provider protocol accepts immutable request messages, expected model identity and limits and returns response text and observed metrics or typed failure. No tool calls are supplied. Reject unexpected tool requests; never execute returned text.

Result contains task/attempt identity, outcome (completed, invalid_request, unavailable, timeout, invalid_response, interrupted, failed), validated proposal on completion, and receipt reference or explicit persistence failure. Completion is structural/runtime success, not task correctness, review readiness or acceptance. No previous dialogue or retrieved repository content enters a fresh request.

## Inference and resource boundaries

Use native Ollama POST /api/chat, non-streaming with structured output; verify actual API support first ([chat API](https://docs.ollama.com/api/chat), [structured outputs](https://docs.ollama.com/capabilities/structured-outputs)). Fake provider and transport enable offline testing.

Proposed initial limits: 8192 context tokens, 1024 generated tokens, 32 KiB serialized request, 64 KiB response, 120-second client deadline, one invocation in flight per CLI process, no automatic retries. Values are starting hypotheses, not measured guarantees. Establish a conservative token budget with reserved output before claiming no truncation; fail closed if the required input bound cannot be verified. Revisit timeout if cold loading requires it. A client timeout is not proof of server cancellation or hardware resource enforcement.

Use literal loopback 127.0.0.1:11434 with no redirects/proxy or cloud fallback; verify local-only service and installed model, not merely the endpoint. A mismatch of expected and observed model identity refuses invocation; unknown identity blocks reproducibility and must be resolved before native acceptance. Record actual backend/quantization where observable. No automated downloads, OS changes, credential access or remote service configuration.

## Permissions and storage

No filesystem, shell, network, GitHub, MCP or lab tools are exposed to the model in M1. The trusted CLI may read explicitly named inputs/config and write to an explicit operator-approved private output location outside the source tree. Validate physical paths, reject symlink escapes and avoid overwriting evidence. No claim of OS sandboxing is made. Treat all task content and model output as untrusted data; they cannot grant permissions.

M2 requires a separate L2 design and adversarial tests. ANDES [ADR-013](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/decisions/ADR-013.md) accepts a narrow macOS measurement mechanism for selected system binaries, not general Python/pytest execution. Worktrees are not security boundaries. Reuse only within tested scope; absent enforcement, refuse tool execution.

## Provenance and verification

Capture unique attempt ID, UTC timestamp, exact request/config/source identities, expected and observed model identity, inference engine version, measured counts and durations, result digest, outcome and omissions. Unknown is not zero. Keep raw prompts/responses, private inputs, credentials and traces out of telemetry by default. Private receipts stay outside the repo. No automatic export.

Future ANDES adapter maps to pinned v1 records and independent caller context, not a new competing governance format. Validate with upstream fixtures before claiming compatibility. Separate six quality dimensions and never give model-generated statements independent verification credit.

M0: minimal packaging and offline hosted checks. M1: offline validation, no-tool/context isolation and failure tests, explicit native smoke with separate evidence; exact-revision independent review. M2+: containment before access. Revert small PRs rather than remove user data or model caches. Change shared interfaces, permissions, dependencies or retention through ADR review.
