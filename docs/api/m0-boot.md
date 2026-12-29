# ARCH-01 / single reference boot profile

**Private trial profile.** ADR-001–004 are accepted. First real guest at 7698d11 on 2026-12-29. See [local commands](../../README.md). Local testing does not close the owner gate.

## Reference machine

| Field | Local trial value |
|---|---|
| Host | Ubuntu 24.04 under WSL2; host and kernel versions captured; native Windows acceleration is a separate comparison |
| Emulator | qemu-system-x86_64, Q35 with TCG only, CPU qemu64, 2 vCPU in one socket, one thread per core, 2048 MiB RAM; only the bootstrap processor runs our entry |
| Firmware | Matched non-Secure-Boot OVMF CODE and VARS pair. Code read-only, fresh copy of the VARS template per trial. No changes to host firmware |
| Media | UEFI-only ISO built with xorriso, matching Limine EFI boot image, boot configuration and original ELF. Single read-only virtual optical drive, no writable disk |
| Console | First serial port to a fresh host pipe, separate diagnostics, no shared monitor. Headless, no reboot, explicit -nic none. No user shares, physical devices, clipboard, host services or shell |
| Completion | Test-only isa-debug-exit, explicit iobase 0xf4, iosize 4, 32-bit writes. Observed success 0x10 → process status 33; failure 0x11 → 35. Observed on pinned QEMU 8.2.2 |
| Limits | Host monotonic launch through exit strictly below 60 s, serial ≤1 MiB, bound diagnostics separately. Kill and reap only the owned child on timeout; preserve partial evidence and report cleanup failure |

Build inputs: stable Rust, Cargo and matching core for x86_64-unknown-none, linker, lockfile, selected features, linker script, Limine release plus matching protocol and binding revision, boot configuration, ISO builder and flags. Pin all packages, transitive sources, guest artifacts, emulator machine version, firmware pair, host tooling and notices in LIC-01. Missing data blocks a run. Rust target notes: [rustc book](https://doc.rust-lang.org/rustc/platform-support/x86_64-unknown-none.html). Launch references: [QEMU options](https://www.qemu.org/docs/master/system/invocation.html), [exit device](https://github.com/qemu/qemu/blob/master/hw/misc/debugexit.c). Links to moving upstream documentation are not pins.

## Handoff sequence

1. UEFI selects the removable EFI entry on the ISO. Limine loads the kernel ELF and services explicit boot requests. The kernel does not call firmware boot services after handoff.
2. Enter the reviewed bootstrap stub. Establish a bounded diagnostic path and check the agreed CPU and stack preconditions before handing control to ordinary Rust code. Record the negotiated [Limine base revision](https://github.com/limine-bootloader/limine-protocol/blob/trunk/PROTOCOL.md); refuse unsupported handoffs, missing required responses or incompatible layouts. Failure before diagnostics is still failure.
3. Validate map count against a fixed cap (4096), required pointers, byte arithmetic and entry ranges before use. Require nonempty usable RAM; reject overflow or conflicting usable regions. Exclude firmware, reserved, kernel, modules, framebuffer and loader-owned allocations. No allocator, secondary CPU startup or user processes are required here.
4. Only the guest writes the terminal COM1 marker specified in [CONTRACT](../CONTRACT.md), flushes the UART within a bound and signals success. A failure emits BOOT_FAIL plus a stable reason or PANIC plus a reason and signals failure; never report success afterwards. No framebuffer criterion.

## Independent identity and evidence

Use a clean checkout and full Git object ID. Store an input manifest as UTF-8 lines of sorted unique ASCII field names, one equals sign and a lowercase SHA-256 digest of each raw input value, terminated by LF. Hash the entire manifest for the build ID. Include source revision, compiler/target/linker artifacts, configuration, resolved dependency lock, boot/protocol inputs and test mode. Use logical field names rather than local paths; exclude the manifest itself, generated binaries and timestamps. The 13 required names are fixed in tools/build_identity.py. Embed the commit and input ID, not a hash of the enclosing image.

Record ELF and ISO hashes separately after packaging; compare the ISO against the independent build record before each run. Never learn expected values from the serial stream. The marker detects mismatches, not malicious tampering. Keep UTC start, monotonic marker and exit times, config and tool identity, CLI arguments, raw serial, stderr, status, run ID and failure reason. No credentials. No reused output, no retries hidden from the series.

QA-01: 20 consecutive fresh successes, same release-candidate image. Report median and nearest-rank p95 launch-to-marker plus all failures. Separately test a stale image, wrong expected identity, suppressed marker, malformed map fixture, injected panic and a hang (including after a marker). A failure case must fail for the expected reason; an absent emulator does not count. An independent reviewer repeats from a clean checkout. After two failed diagnostic cycles, pause feature work and escalate.

**Controls:** verify_m0 checks the paused device set. The launcher removes pause and QMP, uses COM1 on stdio and rechecks the template and private ISO. For the separate no-media control it omits the optical device and requires firmware output, no kernel marker and a bounded host stop. Approval of the records, final profile and milestone remains with Nikita.

## HOST identity experiment

[Reference implementation](../../tools/build_identity.py): the proposed schema takes the full non-null source commit and 13 input digests. The inputs describe Cargo and its lockfile, compiler, target core, linker and linker script, build flags, EFI payload, protocol, boot configuration, ISO builder and flags, and test mode. Use measured nonempty inputs or deterministic bundle manifests, not empty hashes or fabricated placeholder values. Any bindings and transitive artifacts must be represented in the corresponding reviewed bundles. The caller must establish the clean checkout and trust the input record independently.

The media check rewinds the same seekable stream before hashing all bytes. It does not open a file by name, lock it or protect later use from replacement. A real launcher still needs immutable media and an independent package record. Unit tests use synthetic streams. The actual runner uses an independently hashed private copy on a read-only virtual CD. The source checkout, evidence store and pinned loader are trusted; this is not remote attestation.
