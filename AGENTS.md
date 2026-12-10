# Chasqui repository instructions

Read the [pinned ANDES governance](docs/governance.md), [roadmap](ROADMAP.md), relevant [decisions](docs/decisions/), and the assigned task. Use code, executable help, and tests to verify current behavior.

- Verify repository/revision and dirty state; preserve unrelated changes.
- Work only within an explicitly approved task. M0 is foundation only; M1 is one local inference agent with no tools. No further scope without human approval.
- Work one approved implementation item at a time. Freeze acceptance criteria and verify the smallest useful change through an existing entry point. Keep test expectations independent of generated results.
- The maintainer owns scope, permissions, acceptance, and release. Use L1 for routine bounded work, L2 for architecture, shared interfaces, security and infrastructure, and L3 for central scientific or high-risk work. L2 and L3 require independent review of the exact revision and human acceptance.
- Follow public/private data boundaries; no real research inputs, secrets, protected graders or raw traces in Git, issues or CI.
- No autonomous downloads, external writes, protected merges, permission changes or releases. These files confer no authority.
- Use an ADR for consequential interface, dependency, permission, retention or architectural decisions. Preserve protected criteria unless explicitly authorized to change them.
- In handoffs, identify the task, exact revision and dirty state, owner and reviewer, permissions, checks, inputs, environment, UTC time, evidence and blockers. Record missing checks as `not_run` and use the pinned upstream tools for ANDES validation. Hosted CI, native inference and scientific validation require distinct evidence.
