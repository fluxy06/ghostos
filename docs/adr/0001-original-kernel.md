---
id: ADR-001
status: accepted
owner: Nikita
date: 2026-12-28
---

# Start with an original x86-64 kernel

Design toward a pragmatic microkernel. M0 boots an original ELF; temporary early serial diagnostics may be privileged. M1 must demonstrate two separate ring-3 address spaces, containment of user faults and bounded IPC. A successful boot is not isolation.

**Alternative.** A Redox fork may reduce initial work but would change ownership, licensing and architectural constraints. Do not silently substitute it.

**Revisit.** After two failed focused bring-up cycles, stop expanding scope, compare against a known-good reference and return the evidence to Nikita.

Decision source: owner confirmation of ADR-001–004 during kickoff. Original proposal: GhostOS-Research-v0.2, architecture/ADR.md, row 001. This records direction only; no dependency or test result was approved.
