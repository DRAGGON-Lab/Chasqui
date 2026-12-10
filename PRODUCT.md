# Product brief

**Approved direction:** public independently versioned Chasqui repository, XP + Kanban, exactly one local Goldfish initially. Specific design decisions are proposals until accepted.

## Problem and users

Cloud reasoning is valuable for ambiguous engineering and scientific decisions, but bounded tasks can be delegated locally. A raw inference endpoint lacks an explicit task boundary, failure handling, reproducible evidence and authorization. Chasqui serves computational scientists and research software engineers, and later external planning agents.

## Goals

- Single stateless, replaceable local model first.
- Structured, validated task proposals and observable runtime receipts.
- Preserve authority and evidence boundaries; no cloud dependency for local inference.
- Later enable controlled, verifiable execution and diverse agents under ANDES.
- Measure actual productivity, correctness and resource usage rather than assume published benchmarks transfer.

## M0 success

A public-safe documentation baseline, reviewed ADRs, minimal runnable Python package, locked tooling, offline hosted CI and explicit native readiness evidence. The maintainer authorized one early integration spike under [ADR-005](docs/decisions/ADR-005.md), using a local stdio MCP server to request a proposal from one Ollama model. The spike has its own evidence and review requirements. See the [M0 closeout record](docs/evidence/m0-closeout.md).

## M1 user story

As a researcher, I can give a local agent a small synthetic engineering or scientific-text task and obtain a schema-valid proposal and measured receipt or a typed failure without transmitting task content to a cloud provider.

First fixture: extract requirements and limitations from a short synthetic specification. The operator provides independent expected findings and checks; the model must not see protected evaluation criteria. A second request tests context isolation. No repository access or code execution.

M1 acceptance: offline tests pass for request validation, response validation, unavailable provider, timeouts, unexpected tool requests, missing telemetry and context isolation. Native smoke records installed model identity, Ollama version, configuration, outcome and measured performance; it cannot be replaced with a mocked pass. Independent review of the exact candidate and maintainer acceptance are required. Scientific claims remain out of scope.

## Non-goals through M1

MCP scope through M1 is limited to the single local inference-only `delegate` integration authorized by ADR-005. The Goldfish has no MCP client or callable tools. No multi-agent execution, persistent memory, scheduler, autonomous missions, arbitrary shell, model-driven source edits, GitHub operations, GUI, cloud fallback, fine-tuning, instrument control or production service. No replacement of ANDES orientation, lifecycle, evidence verification or Observatory. No public real research data, private transcripts or protected test sets.

## Later research questions

Can heterogeneous local/cloud agents reduce frontier-token use per verified task without decreasing correctness? How do model size, context, independence and routing affect reliability and latency? Evaluate against frozen baselines with protected inputs, negative outcomes, resource accounting and independent domain review. Local inference does not establish scientific validity.
