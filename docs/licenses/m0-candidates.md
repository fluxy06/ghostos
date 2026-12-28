# M0 dependency candidates | LIC-01 | 2026-12-28

**Review only.** No approval, installation, build, guest run or proof of compatibility. This comparison uses official release metadata and documentation, not the contents of any binary archive. It does not update the inventory. No claim that these releases are the newest or suitable for distribution.

## Rust: Linux host, bare-metal target

The [Rust release team](https://blog.rust-lang.org/2026/12/24/Rust-1.101.0/) announced stable **1.101.0** on 2026-12-24. The [versioned distribution manifest](https://static.rust-lang.org/dist/channel-rust-1.101.0.toml) identifies rustc commit `4fe83d837d4fb63f0c49e9bf5c74ea07cb8ced25`. The SHA-256 computed over that manifest matched the [published manifest checksum](https://static.rust-lang.org/dist/channel-rust-1.101.0.toml.sha256): `b750ac42a1da37e4f7cb272b27926dccfd7832a5c502ec5706a4bb9c6e1f441f`. Same-origin consistency only, not independent authentication.

All four candidate entries say `available = true`. The table records the manifest's `xz_hash` for the named archives at `https://static.rust-lang.org/dist/2026-12-24/`. **Archive bytes were not fetched or checked.**

| Archive name | Published SHA-256 |
|---|---|
| `rustc-1.101.0-x86_64-unknown-linux-gnu.tar.xz` | `e4b015cbd2cc8abd44ab79e97f813e9f6053069ef1cb3093829d2f25e1a6baed` |
| `cargo-1.101.0-x86_64-unknown-linux-gnu.tar.xz` | `3e345d27736d3fd84da125f6d9023c493bceaa3a8a6d5007cb3988a28fbca20e` |
| `rust-std-1.101.0-x86_64-unknown-linux-gnu.tar.xz` | `6114df92459b012144a6cdefd7779549344a115cb145d55541a51cba7719b3b4` |
| `rust-std-1.101.0-x86_64-unknown-none.tar.xz` | `1eb55234ab47efbe0cdf2e26d428b8206bb7ec03b8a2f05cc3f276014b49e4a5` |

The first three are HOST candidates for Ubuntu under WSL2. The fourth supplies the guest target libraries. Despite the archive name, the [1.101.0 target documentation](https://raw.githubusercontent.com/rust-lang/rust/1.101.0/src/doc/rustc/src/platform-support/x86_64-unknown-none.md) describes freestanding ELF without Rust `std` or a default allocator. Limine, not the kernel ELF, provides the UEFI entry.

[Rust COPYRIGHT at 1.101.0](https://raw.githubusercontent.com/rust-lang/rust/1.101.0/COPYRIGHT) states Apache-2.0 OR MIT by default, with exceptions. Review the distributed licenses, linker, compiler runtime, linked guest objects and transitive dependencies separately. This list is not a complete installation plan; any installer or binding is another input.

## Limine: release, protocol snapshot and feature revisions

| Item | Candidate and evidence |
|---|---|
| Bootloader | [v12.12.0](https://github.com/Limine-Bootloader/Limine/releases/tag/v12.12.0), published 2026-12-16. [Tag](https://api.github.com/repos/Limine-Bootloader/Limine/git/ref/tags/v12.12.0) resolves to commit `6fc3a9586270de622bf92391b031f7767ee9cd84`. |
| Binary distribution | [Release API](https://api.github.com/repos/Limine-Bootloader/Limine/releases/tags/v12.12.0): `limine-binary.tar.xz`, published SHA-256 `112c67884dcd7c9d3c2305fa039776915ac1bd7d3eb971cb3e744ebb9218ad30`. A separate `.sig` is listed. No signature checked. This is not a checksum for an EFI file or ISO. |
| Protocol documentation | [Snapshot 877c2d4c50e170575f8b8e7fbf7b8fa89b1dc157](https://github.com/Limine-Bootloader/limine-protocol/blob/877c2d4c50e170575f8b8e7fbf7b8fa89b1dc157/PROTOCOL.md), dated 2026-11-14, returned by the [history query before release](https://api.github.com/repos/Limine-Bootloader/limine-protocol/commits?until=2026-12-16T09:15:18Z&per_page=1). This is a proposed documentation pin, not a loader-declared lock. |
| Base revision | **6**. The pinned protocol deprecates 0–5. The [v12.12.0 changelog](https://raw.githubusercontent.com/Limine-Bootloader/Limine/v12.12.0/ChangeLog) records implementation of base 6 in 11.0.0 on 2026-03-23 and includes the later framebuffer rotation extension documented by the November snapshot. Individual request and response revisions are separate. |
| UEFI media | The [tagged README](https://raw.githubusercontent.com/Limine-Bootloader/Limine/v12.12.0/README.md) lists x86-64 UEFI. [Tagged usage](https://raw.githubusercontent.com/Limine-Bootloader/Limine/v12.12.0/USAGE.md) documents `BOOTX64.EFI` and `limine-uefi-cd.bin` for EFI and optical media. The upstream ISO example is hybrid, not proof of the proposed UEFI-only layout. |
| License leads | Loader [COPYING](https://raw.githubusercontent.com/Limine-Bootloader/Limine/v12.12.0/COPYING) matches [BSD-2-Clause](https://spdx.org/licenses/BSD-2-Clause.html); protocol [LICENSE](https://raw.githubusercontent.com/Limine-Bootloader/limine-protocol/877c2d4c50e170575f8b8e7fbf7b8fa89b1dc157/LICENSE) matches [0BSD](https://spdx.org/licenses/0BSD.html). The two notices are distinct. These comparisons do not clear all bundled files or bindings. |

**Compatibility inference, not a test:** the documentation predates the loader release, base 6 is documented on both sides, and the x86-64 protocol calls for System V without FP/SIMD, consistent with the Rust target defaults. This does not prove a specific ELF entry layout, binding version or firmware combination. The Rust publication date need not precede the loader; their interface is the guest binary, not a shared build.

## Before BOOT-01

1. Confirm the host architecture, selected package sources and signing identities independently. Obtain owner authorization before acquiring artifacts. Verify signed metadata and exact archive bytes; split the reviewed inventory into separately hashed inputs.
2. Check the actual EFI payload, its notices and embedded files, and hash the selected members. Check OVMF code/template pairing, QEMU, image builder and dependencies separately. No Rust binding or generated header is selected.
3. Review the linker layout, request delimiters, base-6 acknowledgement and actual loaded revision; reject unsupported or unexpected handoff before success. Check required memory-map and entry assumptions against the pinned specification. Only independent guest trials can validate the pair.
