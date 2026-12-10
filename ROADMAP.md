# Roadmap — XP + Kanban

Pull work: Backlog -> Ready -> In progress -> Independent review -> Verified -> Accepted. Blocked work stays visible. WIP: one implementation item, one review item initially; weekly replenishment/demo and failure-triggered or biweekly retrospective. Track accepted tasks, cycle time, blocked/review time, regressions and observed resources.

| Milestone | Exit gate |
| --- | --- |
| M0 Foundation | Docs and ADRs reviewed, locked minimal package and offline CI, readiness record, independent review and human acceptance |
| M1 Single local Goldfish | One stateless model, strict contracts, typed failures, private receipts, offline and native evidence |
| M2 Controlled tools | Accepted containment ADR, adversarial tests, authorized narrow measurement tool; no arbitrary shell |
| M3 Elephant integration | One bounded delegation via reviewed MCP interface, evidence returned; no cloud fallback |
| M4 Independent verification | Separate context and reviewer, protected fixtures, reproducible check/handoff |
| M5 Multi-agent ecosystem | Registry, multiple provider models and scheduling only after proven single-agent utility |
| M6 ANDES adapter | Verified upstream task/evidence/handoff compatibility; consented Observatory import |
| M7 Evaluation | Frozen comparative protocol, protected tasks, independent scientific review; no automatic promotion |

All future milestones are proposals, not permission grants. Governance applies from M0; M6 means runtime interoperability, not first adoption of ANDES.

[ADR-005](docs/decisions/ADR-005.md) authorized one local stdio delegation spike ahead of M3. Its [smoke evidence](docs/evidence/mcp-smoke.md) covers one synthetic delegation. The [M0 closeout record](docs/evidence/m0-closeout.md) tracks exact-revision evidence and the remaining approval gates.

## Definition of Ready

Explicitly authorized objective, scope, owner/reviewer, baseline and applicable ADRs, rigour, frozen acceptance and evidence, dependencies cleared (or explicit discovery), protected inputs/rights and public classification.

## Definition of Done

Exact revision and applicable acceptance checks with observed evidence; no unresolved hard-gate failures; docs and handoff current; independent review at L2/L3, human acceptance. Separate verification from acceptance. Release requires separate authorization and immutable identity. Failed and incomplete attempts remain recorded.

## Risks

| Risk | Mitigation / trigger |
| --- | --- |
| Scope expansion | WIP one, M0/M1 non-goals, human-reviewed ADR |
| Invalid/local-remote fallback | Strict adapter, fail closed, native local-only evidence |
| Model/engine drift | Pin observed digest and version; re-run relevant checks on changes |
| Memory pressure and latency | One invocation, measured native probe, adjust limits only with review |
| False evidence | Independent checks; no agent self-acceptance; upstream validator where applicable |
| Data exposure | Synthetic public fixtures, private receipts, explicit consent/export |
| Tool escape | No tools until separate containment acceptance |
| ANDES drift | Immutable source pin, compatibility spike and reviewed update |
