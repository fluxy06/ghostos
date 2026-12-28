---
id: ADR-004
status: accepted
owner: Nikita
date: 2026-12-28
---

# Bind authority to objects and keep AI outside the kernel

Use kernel-managed capabilities, memory protection and bounded IPC. Run AI in user space, offline by default; it proposes actions and never authorizes them. Ordinary system functions must work without the model.

**Alternative.** Ambient path access or user-wide authority is too broad. Language safety and prompt instructions do not define a protection boundary.

**Revisit.** Require guest invalid-handle, revocation and isolation tests. Performance concerns motivate measuring IPC, not bypassing access controls.

Decision source: owner confirmation of ADR-001–004 during kickoff. Original proposal: GhostOS-Research-v0.2, architecture/ADR.md, row 004. This records direction only; no dependency or test result was approved.
