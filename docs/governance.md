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

Apply the norms and pull-based development now. No automatic installation, vendoring or import of ANDES modules. M1 Chasqui local records are producer observations, not ANDES v1 records. M6 adapter will demonstrate actual schema and semantic validation using separate operator-owned context and exact upstream identity. If earlier lifecycle adoption is useful, use upstream tooling within its existing tested envelope; do not duplicate or bypass it.

Use separate statuses pass, fail, partial, not_run, not_applicable for functional correctness, engineering quality, mathematical correctness, scientific validity, reproducibility and human understanding. Each has rationale and evidence. An output, exit code or hash alone does not establish independent review or truth. Changes to protected criteria or checks require recorded human approval independent of the task producer. When using ANDES v1 records, the external revision approval must bind the exact predecessor and successor contract digests. L2 architecture and infrastructure require independent exact-revision review and human acceptance.

Private receipts, raw prompts, local paths containing personal details, credentials, research data and protected evaluation remain outside public Git. Public synthetic fixtures require review. No automatic Observatory import; later opt-in export follows the pinned schema, consent and institutional requirements. A consented archive is not a permission grant or approval. Preserve upstream license/attribution and audit exact sources before code reuse.

Pin updates require a reviewed ADR or scoped compatibility task. Do not track floating main silently.
