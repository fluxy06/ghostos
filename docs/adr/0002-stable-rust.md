---
id: ADR-002
status: accepted
owner: Nikita
date: 2026-12-28
---

# Use stable Rust for the kernel

Pin a stable compiler and freestanding target before building. Keep assembly and unsafe operations small, document each safety precondition and obtain independent review. An explicit C-compatible interface at foreign boundaries does not make compiler-specific Rust layouts a public ABI.

**Alternative.** C/C++ could ease library ports but increase manual lifetime obligations. Do not rewrite external compute engines just for language uniformity.

**Revisit.** Document a blocking feature or measured bottleneck, isolate a candidate change and require tests before an exception.

Decision source: owner confirmation of ADR-001–004 during kickoff. Original proposal: GhostOS-Research-v0.2, architecture/ADR.md, row 002. This records direction only; no dependency or test result was approved.
