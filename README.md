# GhostOS | private M0 experiment

An original x86-64 kernel boots in an isolated virtual machine. This is not a desktop, a production OS, or a release. The guest has no Linux kernel, network, host drive or shared folder. WSL2 is only a development host. See [scope](docs/CONTRACT.md), [M0 profile](docs/api/m0-boot.md), [input review](docs/licenses/README.md), [M1 sketch](docs/api/m1-ipc.md).

Nikita accepted the [kernel](docs/adr/0001-original-kernel.md), [stable Rust](docs/adr/0002-stable-rust.md), [VM-first boot](docs/adr/0003-virtual-boot.md) and [authority boundaries](docs/adr/0004-scoped-authority.md). M0 acceptance, redistribution and later proposals are separate decisions.

## Reproduce locally

The canonical checkout is C:\dev\ghostos (work/ARCH-01). All tasks share the local root e7c6f6e. The companion worktrees in C:\dev\ghostos-wt are historical branches, not required inputs. Do not remove or reset them. Results, tool staging and the recovery note live outside Git in C:\dev\ghostos-m0.

Use a normal Ubuntu-24.04 WSL2 user with the exact staged installation. These commands do not install dependencies. Choose a new output directory each time. The checkout must be clean; build from the exact tested commit to compare hashes.

```bash
set -eu
py=/home/ivan/.local/opt/ghostos-m0/ubuntu-20261228/usr/bin/python3.12
repo=/mnt/c/dev/ghostos
out=/mnt/c/dev/ghostos-m0/runs/my-new-run
"$py" -I -B "$repo/tools/verify_host.py"
"$py" -I -B "$repo/tools/verify_m0.py"
"$py" -I -B "$repo/tools/build_m0.py" --out "$out/normal"
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/first"
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/cold20" --trials 20
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/no-media" --no-media --timeout 12
```

For the negative matrix, supply a genuine previous normal build from an ancestor commit with the same tool lock. This is separate from the no-media control. Run after building the checkout's HEAD.

```bash
previous=/mnt/c/dev/ghostos-m0/runs/7698d11/normal
"$py" -I -B "$repo/tools/negative_m0.py" --current "$out/normal" --previous "$previous" --out "$out/negative"
```

- HOST tests use synthetic data. Preflight uses a paused QMP process. Neither counts as a boot.
- The builder reads Git blobs, uses a fresh offline Cargo target, checks ELF segments and reads back the ISO. Build ID covers the source commit plus 13 fields. SHA-256 of finished binaries is reported separately.
- A series stops on the first failure. Never retry into the same series. Inspect raw serial, stderr and trial.json in each attempt. A correct no-media control reports control_ok, zero boot successes and no kernel marker.
- The guest trusts the pinned loader's mappings. No IDT, memory allocator, userspace or persistent storage yet. Synthetic host policy and resource models do not implement guest functionality.
- The separate owner review command is `"$py" -I -B "$repo/tools/check_inventory.py" --gate m0`. Exit 1 means unapproved records; exit 2 means invalid input. Neither tool verification nor a guest boot grants formal acceptance. No external upload or release.
