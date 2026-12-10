# ANDES governance baseline

Normative reference: ANDES commit [097bd91905cb92b0e7033fba9067bc9e4d3653b3](https://github.com/DRAGGON-Lab/ANDES/commit/097bd91905cb92b0e7033fba9067bc9e4d3653b3). This is a source pin for governance, not an installed ANDES release or proof of runtime compatibility.

## Read these sources

- [Constitution](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/CONSTITUTION.md): N01–N12; L0–L3; separate quality dimensions; protected authority.
- [Agent collaboration](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/AGENT.md) and [contribution workflow](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/CONTRIBUTING.md): XP/Kanban, evidence, public boundaries.
- [Project orientation](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/project-context-contract.md): bounded context and source identity.
- [Task/evidence/handoff v1](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/task-evidence-contract.md) and [schema](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/schemas/task-evidence-v1.schema.json): exact byte identities, frozen criteria, independent caller context.
- [Offline task lifecycle](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/task-lifecycle.md), [ADR-013](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/decisions/ADR-013.md), [ADR-014](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/decisions/ADR-014.md): scoped measurement, verification, handoff and transfer.
- [Observatory](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/docs/observatory.md) and [v2 event schema](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/schemas/experience-event-v2.schema.json): consented, normalized metadata and bounded analytics.

## Adoption and boundaries

ANDES owns task authority, acceptance, and handoff. Chasqui produces local proposals and observations. The adapter invokes the pinned upstream validator with a separate operator-owned context. Use upstream tools within their supported scope. Installation, vendoring and imports require explicit approval.

Use separate statuses pass, fail, partial, not_run, not_applicable for functional correctness, engineering quality, mathematical correctness, scientific validity, reproducibility and human understanding. Each has rationale and evidence. An output, exit code or hash alone does not establish independent review or truth. Changes to protected criteria or checks require recorded human approval independent of the task producer. When using ANDES v1 records, the external revision approval must bind the exact predecessor and successor contract digests. L2 architecture and infrastructure require independent exact-revision review and human acceptance.

Private receipts, raw prompts, personal paths, credentials, research data and protected evaluation stay outside public Git. Review synthetic fixtures before publishing. Observatory imports require explicit selection and upstream consent and institutional approval. Preserve upstream licenses and attribution.

Pin updates require a reviewed ADR or scoped compatibility task. Do not track floating main silently.
