# GhostOS | local routing

Read C:\dev\AGENTS.md, README.md and docs/CONTRACT.md before work. The original task descriptions and dependency table are in the private GhostOS-Research-v0.2 packet referenced by the GhostOS vault card.

- Check `git worktree list` and the task path in README.md before editing. A fresh checkout of one task does not include the others.
- Boot or QA: read docs/api/m0-boot.md. Treat it as a proposal until reviewed; check LIC-01 readiness separately.
- Interface changes: docs/api/m1-ipc.md is a proposal, not a frozen ABI. Escalate conflicts to Nikita.
- Run the relevant HOST tests using the commands in README.md. Report guest evidence separately. Missing tools or unapproved inputs block execution.
