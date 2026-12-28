# GhostOS | private local kickoff

Independent desktop OS, internal codename. **No kernel build, guest trial or model inference yet.** See [scope](docs/CONTRACT.md), [terms](GLOSSARY.md), [M0 profile](docs/api/m0-boot.md), [M1 sketch](docs/api/m1-ipc.md) and [host observations](docs/host-preflight.md).

Owner decision, 2026-12-28: [original x86-64 kernel](docs/adr/0001-original-kernel.md), [stable Rust](docs/adr/0002-stable-rust.md), [VM-first boot](docs/adr/0003-virtual-boot.md), [object authority and unprivileged AI](docs/adr/0004-scoped-authority.md). Other proposals are not accepted by implication.

## Local layout before the first approved commit

All five worktrees are **uncommitted and have no base SHA**. There is no remote. The main working directory does not contain copies of the companion worktrees. Do not remove or clean them. Use `git -C C:\dev\ghostos worktree list` and inspect each directory before resuming. Plan one common history before committing independently; there are no branches to merge yet.

| Location | Ownership | Current output |
|---|---|---|
| C:\dev\ghostos | work/ARCH-01 | Decisions, candidate interfaces, build identity and media checks, HOST runner |
| C:\dev\ghostos-wt\QA-01 | work/QA-01 | Serial verdict and bounded child capture with synthetic producers only, no VM launcher |
| C:\dev\ghostos-wt\AI-02 | work/AI-02 | Synthetic permission model and tests; no storage or inference |
| C:\dev\ghostos-wt\LIC-01 | work/LIC-01 | Inventory, metadata check and docs/licenses/m0-candidates.md (unapproved) |
| C:\dev\ghostos-wt\RES-01 | work/RES-01 | Synthetic resource decisions; no real scheduling or performance benchmark |

## Reproduce on this PC

See the [HOST test record](docs/evidence/host-checks-2026-12-28.json) for actual output, input fingerprints and the blocked readiness checks. Results are not a guest benchmark.

From PowerShell, use the existing interpreter. The runner resolves sibling paths from its own file, starts no VM, downloads nothing and does not check release readiness.

```powershell
$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
& $py -B 'C:\dev\ghostos\tools\verify_host.py'
& $py -B 'C:\dev\ghostos-wt\LIC-01\tools\check_inventory.py' --gate m0
& $py -B 'C:\dev\ghostos-wt\RES-01\host\resource\governor.py'
```

The second command is intentionally separate. Exit 1 means dependencies still block the gate; it is not a successful boot and must not be hidden. Exit 2 means invalid inventory. A metadata approval would still require an independent byte-level verification. The two optional engine checks use `--gate ai-llama` and `--gate ai-candle`.

The third command prints the synthetic eight-tick resource trace. It changes no host settings and cannot grant authority. Next: review M0 reference settings with Nikita, complete traceable pins and notices in LIC-01, then obtain independent build and boot evidence. Keep launch logs and model data out of source control.
