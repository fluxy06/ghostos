# Local preflight | 2026-12-28

Read-only observations, not an installation manifest. No BIOS, disk layout, system settings or access policy changes. No model or binary fetched. No remote configured.

- Windows: Git 2.56.0.windows.3; Python 3.14.7 AMD64. No rustup, rustc, cargo, qemu-system-x86_64, qemu-img, limine or xorriso application resolved by Get-Command. No QEMU or OVMF identified under the checked standard installation paths. This is not a machine-wide absence claim.
- WSL2: existing Ubuntu-24.04 started for read-only inspection. Git and clang on PATH. No rustup, rustc, cargo, qemu-system-x86_64, qemu-img, limine or xorriso on the inspected non-login PATH. No matching target or firmware found by the targeted path probes. dpkg-query returned 1 for the combined inventory; git installed, requested qemu-system-x86, ovmf, xorriso, rustc, cargo, mtools and limine not found. WSL warned that a localhost proxy was not mirrored into NAT mode; no network operation attempted from WSL.
- Candidate metadata from the **existing offline Ubuntu package index**, not a download, signature check, current-version claim or authorization. No update performed. Recheck signed origin, actual packages, exact firmware files and dependency closure before use.

| Package | Cached version | SHA-256 advertised for package, not contained files |
|---|---|---|
| qemu-system-x86 (amd64) | 1:8.2.2+ds-0ubuntu1.18 | 14602e262627adac030329d2cecfee5f6c0938b34566ff2ea2d4c9a9eb02430d |
| ovmf (all) | 2024.02-2ubuntu0.10 | 78a6a3a4ffa666f1cb25e9069e4ec9270b5ceac7987b6eefc2674bd3f58a1473 |
| xorriso (amd64) | 1:1.5.6-1.1ubuntu3 | 7a0644fc4bc269d22ce8d27bd39e14b5849b532097265161938a9b216468f84d |

Recheck cache only: `wsl.exe -d Ubuntu-24.04 --cd / --exec /usr/bin/apt-cache -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= --no-all-versions show qemu-system-x86 ovmf xorriso`.

Pending: exact Rust release including target artifacts; Limine release with matching protocol and compatible bindings; selected QEMU machine version and test exit behavior; exact OVMF pair; transitive packages, licensing and owner sign-off. An index hash is not the digest of an installed executable.

## Follow-up: simulated package plan (no changes)

The [cached candidate inventory](evidence/ubuntu-candidates.json) records the delta of an APT simulation with no recommended extras: 3 requested packages and 29 additions, 0 upgrades and 0 removals. Metadata totals: 25,151,264 archive bytes and 108,270 KiB installed size. No download or installation occurred. This is not a full build footprint or a complete dependency closure: previously installed packages, Rust and Limine are not counted.

Ubuntu-origin InRelease metadata for noble, noble-updates and noble-security passed gpgv against the local Ubuntu archive keyring (three exits 0). The latter two snapshots date from 2026-11-05, not 2026-12-28. The check covered those release files only, not the package lists, third-party repositories, package bytes or suitability for installation. Revalidate current signed metadata and review the delta before selecting anything. Do not use the snapshot as an install script or an allowlist.

Rust and Limine candidates are documented separately in the LIC-01 worktree under docs/licenses/m0-candidates.md. Neither candidate is approved.
