"""Build the private UEFI-only M0 trial from a clean local Git revision."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_identity
import verify_m0 as m

MODES = ("normal", "panic-test", "bad-map-test", "silent-test", "hang-test")
CARGO_FLAGS = ["build", "--release", "--frozen", "--target", m.TARGET]
RUST_FLAGS = ["-C", "relocation-model=static", "-C", "link-arg=-T{root}/kernel/linker.ld",
              "--remap-path-prefix={root}=/ghostos"]
ISO_FLAGS = ["-as", "mkisofs", "-R", "-V", "GHOSTOS_M0", "-uid", "0", "-gid", "0",
             "-e", "uefi.bin", "-no-emul-boot", "--modification-date={date}",
             "--set_all_file_dates", "{date}"]


def git(temp, *args):
    return m.run([m.U / "bin/git", "-C", m.ROOT, *args], temp).stdout.strip()


def revision(temp):
    m.require(not git(temp, "status", "--porcelain=v1", "--untracked-files=all"),
              "source checkout is not clean")
    return git(temp, "rev-parse", "--verify", "HEAD")


def sources(temp, commit):
    # Compile a private snapshot of tracked blobs, not ignored or local files.
    names = git(temp, "ls-tree", "-r", "--name-only", commit, "--",
                "kernel", "boot/limine.conf").splitlines()
    for name in names:
        m.require(name == "boot/limine.conf" or (name.startswith("kernel/")
                  and ".." not in Path(name).parts), "unexpected source path")
        out = temp / name
        out.parent.mkdir(parents=True, exist_ok=True)
        data = subprocess.run([m.U / "bin/git", "-C", m.ROOT, "cat-file", "blob",
                               f"{commit}:{name}"], cwd=temp, env=m.environment(temp),
                              capture_output=True, check=True, timeout=10).stdout
        m.require(data and (m.ROOT / name).read_bytes() == data, f"source drift: {name}")
        out.write_bytes(data)


def bundle(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def identity(temp, commit, mode, lock, iso_flags):
    components = lock["components"]
    return build_identity.identify(commit, {
        "boot_config": m.digest(temp / "boot/limine.conf"),
        "build_flags": bundle([CARGO_FLAGS, RUST_FLAGS, m.digest(temp / "kernel/Cargo.toml"),
                               m.digest(m.LOCK), m.digest(m.inventory.INVENTORY)]),
        "cargo": m.digest(m.R / "bin/cargo"),
        "cargo_lock": m.digest(temp / "kernel/Cargo.lock"),
        "iso_builder": m.digest(m.U / "bin/xorriso"),
        "iso_flags": bundle(iso_flags),
        "limine_efi": bundle(components["limine"]["files"]),
        "limine_protocol": bundle(components["limine-protocol"]["files"]),
        "linker": m.digest(m.R / f"lib/rustlib/{m.HOST}/bin/rust-lld"),
        "linker_script": m.digest(temp / "kernel/linker.ld"),
        "rustc": m.digest(m.R / "bin/rustc"),
        "target_core": bundle(components["rust-core"]["files"]),
        "test_mode": sha256(mode.encode("ascii")).hexdigest(),
    })


def check_elf(data):
    m.require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01", "not ELF64 LE")
    kind, machine, _, entry, offset = struct.unpack_from("<HHIQQ", data, 16)
    stride, count = struct.unpack_from("<HH", data, 54)
    m.require((kind, machine, stride) == (2, 62, 56) and 1 <= count <= 16
              and offset + stride * count <= len(data), "not static x86-64 ELF")
    previous, executable, flags_seen = 0, False, []
    for i in range(count):
        kind, flags, start, addr, _, size, mem, _ = struct.unpack_from(
            "<IIQQQQQQ", data, offset + stride * i)
        m.require(kind not in (2, 3), "dynamic loader not allowed")
        if kind != 1:
            continue
        m.require(0xffff800000000000 <= addr and addr % 4096 == 0
                  and previous <= addr and addr + mem <= 1 << 64 and mem
                  and size <= mem and start + size <= len(data), "invalid load segment")
        flags_seen.append(flags)
        previous = addr + mem
        executable |= flags == 5 and addr <= entry < addr + size
    m.require(flags_seen == [6, 5, 4, 6] and executable, "bad permissions or entry")
    return hex(entry)


def compile_kernel(temp, ident, mode):
    env = m.environment(temp)
    env.update(GHOSTOS_BUILD_ID=ident.build_id, GHOSTOS_COMMIT=ident.commit,
               CARGO_ENCODED_RUSTFLAGS="\x1f".join(x.format(root=temp) for x in RUST_FLAGS))
    args = [m.R / "bin/cargo", *CARGO_FLAGS, "--manifest-path", temp / "kernel/Cargo.toml",
            "--target-dir", temp / "target"]
    if mode != "normal":
        args += ["--features", mode]
    proc = subprocess.run(args, cwd=temp, env=env, timeout=60, capture_output=True, text=True)
    m.require(proc.returncode == 0, f"cargo failure: {proc.stderr[:1500]}")
    return temp / "target" / m.TARGET / "release/ghostos-kernel"


def package(temp, elf, flags):
    tree = temp / "media"
    (tree / "EFI/BOOT").mkdir(parents=True)
    (tree / "boot").mkdir()
    shutil.copyfile(elf, tree / "boot/kernel.elf")
    shutil.copyfile(temp / "boot/limine.conf", tree / "limine.conf")
    shutil.copyfile(m.L / "BOOTX64.EFI", tree / "EFI/BOOT/BOOTX64.EFI")
    shutil.copyfile(m.L / "limine-uefi-cd.bin", tree / "uefi.bin")
    iso = temp / "ghostos.iso"
    exe = m.U / "bin/xorriso"
    m.run([exe, *flags, "-o", iso, tree], temp)
    report = m.run([exe, "-indev", iso, "-report_el_torito", "plain"], temp)
    images = [line for line in report.stdout.splitlines() if "El Torito boot img" in line]
    m.require(len(images) == 1 and "UEFI" in images[0], "expected exactly one UEFI image")
    m.run([exe, "-osirrox", "on", "-indev", iso, "-extract", "/", temp / "readback"], temp)
    for path in tree.rglob("*"):
        if path.is_file():
            m.require(m.digest(path) == m.digest(temp / "readback" / path.relative_to(tree)),
                      f"ISO readback failed for {path.name}")
    return iso


def build(out, mode):
    m.require(out.is_absolute() and not out.exists() and not out.is_symlink()
              and all(not out.resolve().is_relative_to(root.resolve())
                      for root in (m.ROOT, m.PREFIX)), "use a fresh absolute external directory")
    lock = m.check_lock()
    with tempfile.TemporaryDirectory(prefix="ghostos-build-", dir="/tmp") as name:
        temp = Path(name)
        commit = revision(temp)
        sources(temp, commit)
        epoch = int(git(temp, "show", "-s", "--format=%ct", commit))
        date = datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y%m%d%H%M%S00")
        flags = [opt.format(date=date) for opt in ISO_FLAGS]
        ident = identity(temp, commit, mode, lock, flags)
        elf = compile_kernel(temp, ident, mode)
        entry = check_elf(elf.read_bytes())
        iso = package(temp, elf, flags)
        m.require(revision(temp) == commit, "checkout changed during build")
        record = {"commit": commit, "build_id": ident.build_id, "mode": mode,
                  "iso_sha256": m.digest(iso), "elf_sha256": m.digest(elf),
                  "entry": entry, "lock_sha256": m.digest(m.LOCK), "iso_flags": flags,
                  "cargo_flags": CARGO_FLAGS, "rust_flags": RUST_FLAGS}
        out.mkdir(parents=True)
        for src, dst in ((elf, "kernel.elf"), (iso, "ghostos.iso")):
            shutil.copyfile(src, out / dst)
            m.require(m.digest(src) == m.digest(out / dst), f"copy error: {dst}")
        (out / "inputs.txt").write_bytes(ident.manifest)
        (out / "build.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n",
                                        encoding="ascii")
        print(json.dumps({k: record[k] for k in ("commit", "build_id", "mode", "iso_sha256",
                                                 "elf_sha256", "entry")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=MODES, default="normal")
    args = parser.parse_args()
    try:
        build(args.out, args.mode)
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"M0 BUILD FAILED: {exc}")
