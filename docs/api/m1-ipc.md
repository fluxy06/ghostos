# ARCH-01 / M1 interface sketch

Proposal for the API-01 owner. Not a stable ABI, SDK or implementation. No syscall numbers assigned. Nikita authorized starting M1 after the technical M0 checks. Freeze the ABI separately after review.

## System call proposal

For the x86-64 syscall entry only: RAX selector; RDI, RSI, RDX, R10, R8, R9 carry up to six 64-bit arguments. Return numeric status in RAX (zero success), optional value in RDX (zero on error); RCX and R11 clobbered. This is not a Rust or foreign function convention. User pointers are local syscall arguments only. Check bounds, overflow, alignment, access rights and page coverage, then use a bounded kernel snapshot before parsing. No unrestricted physical address mapping.

## Message proposal

Little-endian, explicit offsets, no native structure casts. Header version 1.0, 32 bytes:

| Offset | Type | Field |
|---:|---|---|
| 0 | u32 | magic: four wire bytes GIPC |
| 4 | u32 | major |
| 8 | u32 | minor |
| 12 | u32 | message kind |
| 16 | u64 | request ID for correlation, never authority |
| 24 | u32 | payload length in bytes |
| 28 | u32 | flags; all reserved for v1.0 |

Reject unknown versions, kinds, flags, truncation, trailing bytes, invalid text, lengths above 4096 bytes or arithmetic overflow before allocation or mutation. Channel limits proposed per direction: 32 queued frames, 64 KiB including headers, at most one attached capability per frame, 16 in flight. All limits apply simultaneously. No user pointer or trusted caller/handle number in payload. Reserve receiver slots and queue capacity atomically or do nothing. Return typed errors for invalid input, denial, unsupported version, unavailable capacity, timeout, cancellation and memory exhaustion.

## Authority and lifetime

Resolve the caller from the endpoint. Use process-local slots with generations and retire before generation wrap. Send an attenuated kernel-managed copy, never new rights. Closing a local handle releases that reference; revocation blocks new use through all derived copies, including queued ones. Revalidate at dequeue and use. Drop queued references on cancellation, deadline or endpoint death with no double delivery. No claim to revoke previously read data; shared mappings and in-flight I/O semantics require a separate design.

## Gate

Repeat 100 guest trials: two isolated user processes, timer preemption, successful bounded IPC, one invalid access terminates only the offender; the survivor still communicates with a trusted peer. Negative tests: bad pointer/page crossing, malformed envelope, stale generation, wrong rights, escalation, revoke while queued, exhaustion, timeout, cancellation, peer death, no reference leaks. Check kernel health throughout. Host unit tests do not satisfy SEC-01.

Open: one schema owner, numeric selectors and errors, version negotiation, transcript fixtures, per-process quotas, cancellation ordering, trap return review and the final IPC transfer contract.
