# Agent collaboration

Read [AGENTS.md](AGENTS.md), [governance](docs/governance.md), [PRODUCT.md](PRODUCT.md), [ARCHITECTURE.md](ARCHITECTURE.md), applicable ADRs and the assigned task.

## Authority and roles

Human maintainer approves scope, consequential decisions, permissions, public publication, acceptance and release. ChatGPT/planning agent clarifies and decomposes work, resolves design proposals with the maintainer and reviews intent. Codex executes a bounded approved task, tests, documents and returns evidence. Independent reviewer evaluates the exact revision; it is not the final approving human. The future local Goldfish is a task producer, not an authority.

## Workflow (XP + Kanban)

Record repository identity, HEAD, dirty state, applicable governance pin, objective, owner, reviewer, scope, non-goals, risk/rigour, acceptance criteria and evidence before implementing. Preserve unrelated changes. Use the next unblocked task, WIP one implementation item. Prefer failing-first behavioral tests, smallest viable change, refactor, rerun. Update docs when actual behavior changes. Keep tests independent of generated output; never weaken protected criteria. Use small PRs. Do not install tools, make new external calls, change permissions, publish, merge or release unless specifically authorized.

Use L1 for routine bounded work; L2 for architecture, shared interfaces, security and infrastructure; L3 for central scientific/high-risk work. Independent review and human acceptance for L2/L3. Escalate uncertainty, cost/security, data protection, new dependencies and unapproved scope changes. Follow [ANDES Constitution](https://github.com/DRAGGON-Lab/ANDES/blob/097bd91905cb92b0e7033fba9067bc9e4d3653b3/CONSTITUTION.md), including ordered definitions after equations and separate scientific/mathematical/engineering assessments.

Do not confuse a passing CI test with native inference or scientific validation. Docker is not a prerequisite. No speculative command or capability claims. Stop at the approved milestone; do not start M1 while completing M0.

## Handoff

Report objective, exact revision and dirty state, owner/reviewer, permissions, changes, actual check commands, input identities, environment, UTC timestamp, result and artifact references, failures/omissions, decisions and next unblocked action. Use pass/fail/partial/not_run/not_applicable with rationale for each applicable quality dimension; no composite acceptance score. Preserve failure and timeout evidence privately. If ANDES validated records are required, use the pinned upstream tools and separate operator authority; this Markdown is not a substitute for machine validation.

Use ADRs for shared interfaces, dependency/architecture choices, permissions, retention or consequential refactors. Record status, alternatives, risks, rationale, verification and revisit triggers. ChatGPT should revisit consequential design changes before Codex implements them.
