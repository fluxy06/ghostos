# GhostOS | ARCH-01 | 2026-12-28

Nikita approved ADR-001 through ADR-004 in the kickoff conversation. No other ADR, dependency, distribution, API freeze or milestone is approved. Source: GhostOS-Research-v0.2 (internal); detailed launch and M1 proposals still require review. No base commit. This workspace has no remote.

## Scope

Build an independent desktop OS. Start with a small original x86-64 kernel targeting a pragmatic microkernel, pinned stable Rust, minimal reviewed assembly, Limine + OVMF + QEMU only. Capabilities and memory isolation underpin IPC. AI stays outside the kernel, offline by default. Ordinary workflows must survive disabling AI. The first demonstration is a real guest boot, not a desktop or AI demo.

## M0 candidate interface for independent QA design

- Reference: Q35/TCG, x86-64, 2 vCPU (bootstrap processor only), 2048 MiB, private fresh OVMF variables, immutable boot media, no NIC, shares, passthrough or host drives. New process and COM1 capture per trial. Strictly less than 60 s total on the monotonic clock; capture through process exit, at most 1 MiB per serial log.
- QA obtains expected lowercase 40-hex source commit and separate 64-hex build input ID from a trusted host record, never the guest. Exact ASCII COM1 line: `BOOT_OK <commit> <build_id>\n` (accept CRLF); one success marker only. Treat malformed/embedded/duplicate markers, any BOOT_FAIL or PANIC diagnostic, serial truncation, timeout or wrong exit as failure. Candidate QEMU isa-debug-exit guest values 16/17 map to host exits 33/35. Exit alone is insufficient.
- Negative fixtures: missing/stale marker, wrong build from same commit, duplicate, contradictory output, timeout after success, incorrect exit, injected guest panic. Offline parser fixtures are HOST only. Real acceptance requires independent clean checkout, matching image digest, validated handoff, 20 consecutive cold boots and actual guest negatives with raw logs.
- M1: separate user address spaces, bounded versioned IPC, kernel-derived identities, attenuated rights, no wire pointers, no unrestricted physical mapping. See docs/api for proposals; no implementation authorization for M1.

## Allowed preparation in parallel

- QA-01: HOST-only serial verdict tests for the proposal; no VM or substitute guest proof.
- AI-02: HOST-only synthetic policy model. A model may propose but never authorize. Trusted review binds a one-use grant to exact operation, object/version, immutable arguments, session, identity and expiry. Refuse replay, changed conditions, wrong scope and unbounded input. No real files, network, shell, actual model or implicit credentials.
- LIC-01: create inventory and checks, keep unknowns blocked; no downloads or installs. Pre-existing Python standard library only for all host checks; not a target dependency.
- BOOT-01 and AI-01 require approved provenance and licenses, not just ADR approval. No code that boots a machine, external inference, public CI, system modifications or publication.

### Follow-up: HOST experiments only (2026-12-28)

- QA-01: test bounded collection and process lifecycle using only controlled Python fixtures. Keep capture data in memory, no generated guest logs, no VM launcher. Capture timeouts must not count as a clean exit.
- RES-01: model the proposed resource policy from the founder vision with deterministic synthetic traces and standard-library tests. No operating-system controls, network, real resource monitoring or claims about native performance. This is exploratory work, not acceptance of ADR-012.
- LIC-01: compare public upstream metadata for candidate versions in a separate review note. Do not fetch or execute packages. Candidate observations never authorize a dependency.

## Evidence

Report proposals, HOST fixtures and guest runs separately. Each report names task, command, actual result, limits and remaining blocker. Fail closed; do not generate fake guest evidence. No commit, merge, external upload or release without explicit owner instruction.
