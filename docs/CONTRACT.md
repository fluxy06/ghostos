# GhostOS | ARCH-01 | 2026-12-28

Nikita approved ADR-001 through ADR-004 in the kickoff conversation. No other ADR, dependency, distribution, API freeze or milestone is approved. Source: GhostOS-Research-v0.2 (internal); detailed launch and M1 proposals still require review. The local Git root is e7c6f6e. The owner authorized a private GitHub backup with the original history, not public distribution.

## Scope

Build an independent desktop OS. Start with a small original x86-64 kernel targeting a pragmatic microkernel, pinned stable Rust, minimal reviewed assembly, Limine + OVMF + QEMU only. Capabilities and memory isolation underpin IPC. AI stays outside the kernel, offline by default. Ordinary workflows must survive disabling AI. The first demonstration is a real guest boot, not a desktop or AI demo.

## M0 candidate interface for independent QA design

- Reference: Q35/TCG, x86-64, 2 vCPU (bootstrap processor only), 2048 MiB, private fresh OVMF variables, immutable boot media, no NIC, shares, passthrough or host drives. New process and COM1 capture per trial. Strictly less than 60 s total on the monotonic clock; capture through process exit, at most 1 MiB per serial log.
- QA obtains expected lowercase 40-hex source commit and separate 64-hex build input ID from a trusted host record, never the guest. Exact ASCII COM1 line: `BOOT_OK <commit> <build_id>\n` (accept CRLF); one success marker only. Treat malformed/embedded/duplicate markers, any BOOT_FAIL or PANIC diagnostic, serial truncation, timeout or wrong exit as failure. Candidate QEMU isa-debug-exit guest values 16/17 map to host exits 33/35. Exit alone is insufficient.
- Negative fixtures: missing/stale marker, wrong build from same commit, duplicate, contradictory output, timeout after success, incorrect exit, injected guest panic. Offline parser fixtures are HOST only. Real acceptance requires independent clean checkout, matching image digest, validated handoff, 20 consecutive cold boots and actual guest negatives with raw logs.
- M1: separate user address spaces, bounded versioned IPC, kernel-derived identities, attenuated rights, no wire pointers, no unrestricted physical mapping. See docs/api for proposals; the owner requested M1 work on 2026-12-29; start with MEM-01 and API-01, without implying a frozen ABI or release approval.

## Local M0 authorization (2026-12-29)

Nikita requested local source commits, development tools, WSL2 solely as a host, and a real isolated kernel trial with the ten verified inputs. This supersedes the original HOST-only restriction for BOOT-01 and QA-01 only. A successful local experiment does not approve any dependency record, distribution or milestone. Keep the owner gate separate. Verify pinned files before each build and test series; do not boot on physical hardware.

- QA-01: an additional no-media run must show working firmware but no guest success. It never contributes to the 20. A missing QEMU or broken launch is not a negative result.
- LIC-01: preserve provenance, exact pins, local license references and unresolved distribution questions. A digest is not a license grant.
- AI-02 and RES-01: synthetic HOST work only. No actual model, host controls, network, shell actions, or implicit credentials. M4 cache comparison is backlog only.

## Evidence

Report proposals, HOST fixtures and guest runs separately. Each report names task, command, actual result, limits and remaining blocker. Fail closed; do not generate fake guest evidence. No commit, merge, external upload or release without explicit owner instruction.
