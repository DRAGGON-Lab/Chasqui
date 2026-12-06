# Chasqui repository instructions

Start with [governance](docs/governance.md) (pinned ANDES norms and authority), [AGENT.md](AGENT.md), [PRODUCT.md](PRODUCT.md), [ARCHITECTURE.md](ARCHITECTURE.md), relevant ADRs and assigned task in [foundation-tasks.md](docs/foundation-tasks.md).

- Verify repository/revision and dirty state; preserve unrelated changes.
- Work only within an explicitly approved task. M0 is foundation only; M1 is one local inference agent with no tools. No further scope without human approval.
- Use XP + Kanban, smallest behavior-verified PR, frozen acceptance criteria and evidence-bearing handoff. Independent review for L2/L3; human acceptance.
- Follow public/private data boundaries; no real research inputs, secrets, protected graders or raw traces in Git, issues or CI.
- No autonomous downloads, external writes, protected merges, permission changes or releases. These files confer no authority.
- Proposed components and commands are not implemented facts. Record missing checks as not_run and all blockers truthfully.
