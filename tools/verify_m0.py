"""Offline local M0 preflight. No OS boot or release decision is made here."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_inventory as inventory

PREFIX = Path.home() / ".local/opt/ghostos-m0"
UBUNTU = "ubuntu-20261228"
RUST = "rust-1.101.0"
U = PREFIX / UBUNTU / "usr"
R = PREFIX / RUST
L = PREFIX / "limine"
TARGET = "x86_64-unknown-none"
HOST = "x86_64-unknown-linux-gnu"
LOCK = ROOT / "docs/licenses/m0.lock.json"
PACKAGES = ROOT / "docs/licenses/ubuntu-packages.json"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_record(directory):
    """Cover regular files and link targets; never traverse symlinked directories."""
    require(directory.is_dir() and not directory.is_symlink(), "invalid tool root")
    records = {}
    for path in sorted(directory.rglob("*")):
        name = path.relative_to(directory).as_posix()
        if path.is_symlink():
            records[name] = ["link", os.readlink(path)]
        elif path.is_file():
            records[name] = ["file", digest(path)]
        elif not path.is_dir():
            raise ValueError(f"unexpected file type: {name}")
    require(records, "empty install")
    canonical = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    return {"entries": len(records), "sha256": hashlib.sha256(canonical).hexdigest()}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=inventory.unique_object)


def verify_files(lock, rows, prefix):
    components = lock["components"]
    require(set(components) == inventory.M0, "incomplete M0 component lock")
    require(set(lock["trees"]) == {UBUNTU, RUST, "limine"}, "incomplete tree lock")
    for folder, expected in lock["trees"].items():
        require(tree_record(prefix / folder) == expected, f"installation drift: {folder}")
    for name, spec in components.items():
        row = rows[name]
        require(row["status"] in ("verified", "approved"), f"{name}: not verified")
        require(spec["pin"] == row["pin"] and spec["source_sha256"] == row["sha256"]
                and spec["source"] == row["artifact_url"], f"{name}: inventory mismatch")
        require(spec["files"] and row["license_path"] in spec["files"],
                f"{name}: missing evidence")
        for relative, expected in spec["files"].items():
            file = prefix / relative
            require(not Path(relative).is_absolute() and ".." not in Path(relative).parts
                    and file.resolve().is_relative_to(prefix.resolve())
                    and file.is_file() and digest(file) == expected, f"{name}: bad {relative}")


def check_lock():
    require(sys.platform == "linux" and os.geteuid() != 0, "use a normal WSL Ubuntu user")
    require(Path(sys.executable).samefile(U / "bin/python3.12")
            and sys.flags.isolated and sys.dont_write_bytecode,
            "use the pinned ubuntu-20261228/usr/bin/python3.12 -I -B")
    lock = load(LOCK)
    require(lock["schema"] == 1, "unknown lock schema")
    require(digest(PACKAGES) == lock["ubuntu_index_sha256"], "package record changed")
    rows = inventory.validate(load(inventory.INVENTORY))
    verify_files(lock, rows, PREFIX)
    return lock


def environment(temp):
    # No inherited library overrides, proxy variables, user cargo or git config.
    return {
        "HOME": str(temp), "LANG": "C", "LC_ALL": "C",
        "PATH": f"{R}/bin:{U}/bin:/usr/bin:/bin",
        "LD_LIBRARY_PATH": f"{U}/lib/x86_64-linux-gnu",
        "QEMU_MODULE_DIR": f"{U}/lib/x86_64-linux-gnu/qemu",
        "GIT_EXEC_PATH": f"{U}/lib/git-core", "GIT_CONFIG_NOSYSTEM": "1",
        "CARGO_HOME": str(temp / "cargo"), "CARGO_NET_OFFLINE": "true",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def run(args, temp, *, data=None, timeout=30):
    result = subprocess.run(args, cwd=temp, env=environment(temp), text=True,
                            input=data, capture_output=True, timeout=timeout)
    require(result.returncode == 0, f"{Path(args[0]).name} exit {result.returncode}: "
            f"{result.stderr[:500]}")
    return result


def rust_probe(temp):
    # Library only: not a kernel, a guest, or an executable.
    (temp / "Cargo.toml").write_text(
        '[package]\nname="m0_probe"\nversion="0.0.0"\nedition="2021"\n'
        '[lib]\npath="lib.rs"\n', encoding="ascii")
    (temp / "lib.rs").write_text(
        '#![no_std]\npub fn next(n: u32) -> u32 { n.wrapping_add(1) }\n', encoding="ascii")
    cargo = R / "bin/cargo"
    run([cargo, "generate-lockfile", "--offline"], temp)
    hashes = []
    for name in ("first", "second"):
        out = temp / name
        run([cargo, "build", "--frozen", "--release", "--lib", "--target", TARGET,
             "--target-dir", out], temp)
        hashes.append(digest(out / TARGET / "release/libm0_probe.rlib"))
    require(hashes[0] == hashes[1], "repeated Rust fixture builds differ")
    return hashes[0]


def optical_probe(temp):
    tree = temp / "media"
    efi = tree / "EFI/BOOT"
    efi.mkdir(parents=True)
    shutil.copyfile(L / "BOOTX64.EFI", efi / "BOOTX64.EFI")
    shutil.copyfile(L / "limine-uefi-cd.bin", tree / "uefi.bin")
    iso = temp / "fixture.iso"
    exe = U / "bin/xorriso"
    run([exe, "-as", "mkisofs", "-R", "-e", "uefi.bin", "-no-emul-boot",
         "-o", iso, tree], temp)
    report = run([exe, "-indev", iso, "-report_el_torito", "plain"], temp)
    images = [line for line in report.stdout.splitlines() if "El Torito boot img" in line]
    require(len(images) == 1 and "UEFI" in images[0], "not one UEFI optical image")
    return iso


def machine_args(temp, iso, variables):
    code = U / "share/OVMF/OVMF_CODE_4M.fd"
    require(iso == temp / "fixture.iso" and variables == temp / "vars.fd"
            and not iso.is_symlink() and not variables.is_symlink(), "unexpected media")
    return [U / "bin/qemu-system-x86_64", "-S", "-no-user-config", "-nodefaults",
            "-L", U / "share/qemu", "-display", "none", "-nic", "none",
            "-monitor", "none", "-serial", "none", "-parallel", "none", "-qmp", "stdio",
            "-no-reboot", "-sandbox", "on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny",
            "-machine", "pc-q35-8.2,accel=tcg", "-cpu", "qemu64", "-m", "2048",
            "-smp", "2,sockets=1,cores=2,threads=1", "-device", "isa-debug-exit,iobase=0xf4,iosize=4",
            "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={code}",
            "-drive", f"if=pflash,unit=1,format=raw,file={variables}",
            "-drive", f"if=none,id=fixturecd,media=cdrom,format=raw,readonly=on,file={iso}",
            "-device", "ide-cd,drive=fixturecd,bus=ide.0"]


def check_machine(info, expected):
    status = info["query-status"]
    require(status["status"] == "prelaunch" and status["running"] is False,
            "CPU not held before boot")
    require(len(info["query-cpus-fast"]) == 2 and
            info["query-memory-size-summary"]["base-memory"] == 2 * 1024**3, "machine mismatch")
    devices = [d for bus in info["query-pci"] for d in bus["devices"]]
    require(sorted(d["class_info"]["class"] for d in devices) == [262, 1536, 1537, 3077]
            and info["query-rx-filter"] == [], "unexpected PCI device or network")
    blocks = info["query-block"]
    require(len(blocks) == len(expected), "unexpected block count")
    actual = {}
    for device in blocks:
        item = device["inserted"]
        require(item["drv"] == "raw" and item["backing_file_depth"] == 0, "unexpected format")
        actual[device["device"]] = (item["file"], item["ro"])
    require(actual == expected, "unapproved disk or wrong read-only state")


def qemu_probe(temp, iso):
    firmware = U / "share/OVMF"
    variables = temp / "vars.fd"
    shutil.copyfile(firmware / "OVMF_VARS_4M.fd", variables)
    require((firmware / "OVMF_CODE_4M.fd").stat().st_size + variables.stat().st_size
            == 4 * 1024**2, "firmware size mismatch")
    # There is deliberately no command to resume the CPU.
    requests = ["qmp_capabilities", "query-status", "query-block", "query-pci",
                "query-cpus-fast", "query-memory-size-summary", "query-rx-filter", "quit"]
    data = "".join(json.dumps({"execute": q, "id": q}) + "\n" for q in requests)
    result = run(machine_args(temp, iso, variables), temp, data=data, timeout=15)
    require(not result.stderr.strip(), f"QEMU diagnostics: {result.stderr[:400]}")
    messages = [json.loads(line) for line in result.stdout.splitlines()]
    require(not any("error" in m or m.get("event") == "RESUME" for m in messages),
            "QMP error or unexpected resume")
    info = {m["id"]: m["return"] for m in messages if "id" in m}
    require(set(info) == set(requests), "incomplete QMP response")
    check_machine(info, {"pflash0": (str(firmware / "OVMF_CODE_4M.fd"), True),
                         "pflash1": (str(variables), False), "fixturecd": (str(iso), True)})


def main():
    require(sys.platform == "linux" and os.geteuid() != 0, "run as normal WSL Ubuntu user")
    lock = check_lock()
    print(f"Verified files for {len(lock['components'])}/10 pinned local components", flush=True)
    with tempfile.TemporaryDirectory(prefix="m0-check-", dir="/tmp") as name:
        temp = Path(name)
        for args in ([U/"bin/git", "--version"], [U/"bin/python3.12", "-B", "--version"],
                     [R/"bin/rustc", "--version"], [R/"bin/cargo", "--version"],
                     [R/f"lib/rustlib/{HOST}/bin/rust-lld", "-flavor", "gnu", "--version"],
                     [U/"bin/qemu-system-x86_64", "--version"], [U/"bin/xorriso", "-version"]):
            result = run(args, temp)
            print(result.stdout.strip().splitlines()[0])
        print("Two identical offline no_std libraries:", rust_probe(temp), flush=True)
        qemu_probe(temp, optical_probe(temp))
        print("QMP prelaunch: TCG Q35; 2 CPUs, 2048 MiB; no NIC, shares or physical disks; "
              "firmware and UEFI ISO read-only; disposable VARS; CPUs never resumed.")
    print("Local tool check only. No kernel boot, owner acceptance or redistribution clearance.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"M0 CHECK FAILED: {exc}")
