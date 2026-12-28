---
id: ADR-003
status: accepted
owner: Nikita
date: 2026-12-28
---

# Boot in a virtual machine first

Use Limine with UEFI firmware (OVMF) in QEMU on x86-64. Start with Q35. The reference launch profile is a separate proposal. No physical target, media installation, device passthrough or custom loader.

**Alternative.** A custom loader or a real PC would mix firmware and driver bring-up with kernel entry. VirtIO devices are for later milestones.

**Revisit.** Revisit after M0 or if build or licensing evidence blocks this path. Success requires verified guest output and failure paths, not a simulator message.

Decision source: owner confirmation of ADR-001–004 during kickoff. Original proposal: GhostOS-Research-v0.2, architecture/ADR.md, row 003. This records direction only; no dependency or test result was approved.
