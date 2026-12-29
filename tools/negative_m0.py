"""Reproduce the rejection matrix. These runs NEVER contribute to a positive series."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "host/test"), str(ROOT / "tools")]
import build_m0
import guest_run as guest
import verify_m0 as m


def negative(out, name, bundle, expected, lock, reason, status, marker, *, timeout=False):
    """Check the actual reason, never merely a nonzero runner result."""
    path = out / name
    guest.save(out / (name + "-expected.json"), expected)
    info = guest.trial(path, bundle, expected, lock, False, 12)
    serial = (path / "serial.log").read_bytes()
    m.require(not info["boot_ok"] and info["reason"] == reason
              and info["exit_code"] == status and info["timed_out"] == timeout
              and info["error"] == (reason if status is None else "")
              and not info["truncated"]
              and not (path / "stderr.log").read_bytes().strip(), f"{name}: {info['reason']}")
    if status is None:
        m.require(info["pid"] is None and not serial, f"{name}: emulator started")
    else:
        m.require(info["pid"] and serial, f"{name}: guest proof missing")
        if marker:
            m.require(marker in serial.split(b"\n"), f"{name}: diagnostic not present")
        if status == 35 or not marker:
            m.require(b"BOOT_OK" not in serial, f"{name}: unexpected success")
        if status == 33 and not marker:
            m.require(b"\nLIMINE_BASE 6\n" in serial, f"{name}: no kernel entry evidence")
    print(f"{name}: rejected ({reason})", flush=True)
    return {"case": name, "reason": reason, "exit_code": status, "serial_sha256": info["serial_sha256"]}


def success_line(record):
    return f"BOOT_OK {record['commit']} {record['build_id']}".encode("ascii")


def matrix(current, previous, out):
    lock = m.check_lock()
    m.require(all(p.is_absolute() for p in (current, previous, out)), "use absolute paths")
    m.require(all(not out.resolve().is_relative_to(root.resolve()) for root in
                  (m.ROOT, m.PREFIX, current, previous)), "use a fresh external output path")
    records = []
    for path in (current, previous):
        record = guest.check_manifest(path / "build.json", 1)
        m.require(record["mode"] == "normal" and m.digest(guest.trusted_file(
            path / "ghostos.iso")) == record["iso_sha256"], "expected a real normal image")
        records.append(record)
    now, old = records
    with tempfile.TemporaryDirectory(dir="/tmp") as name:
        temp = Path(name)
        m.require(build_m0.revision(temp) == now["commit"] != old["commit"],
                  "expected HEAD and a different older commit")
        build_m0.git(temp, "merge-base", "--is-ancestor", old["commit"], now["commit"])
    out.mkdir(parents=True)
    guest.save(out / "current.json", now)
    guest.save(out / "previous.json", old)
    rows = []
    # The same authentic old image tests two separate defenses. First the
    # expected ISO hash differs; then authorize ONLY that old ISO's bytes but
    # require the current commit and build ID on COM1.
    rows.append(negative(out, "stale-media", previous, now, lock,
                         "ISO hash mismatch", None, None))
    wrong = dict(old, commit=now["commit"], build_id=now["build_id"])
    rows.append(negative(out, "stale-guest", previous, wrong, lock,
                         "invalid or absent guest marker", 33, success_line(old)))
    for mode, status, diagnostic in (("panic-test", 35, b"PANIC rust"),
                                     ("bad-map-test", 35, b"BOOT_FAIL map"),
                                     ("silent-test", 33, None), ("hang-test", -9, None)):
        bundle = out / (mode + "-bundle")
        build_m0.build(bundle, mode)
        alt = guest.check_manifest(bundle / "build.json", 1)
        m.require(alt["commit"] == now["commit"] and alt["build_id"] != now["build_id"]
                  and alt["mode"] == mode, "test identity mismatch")
        if mode == "panic-test":
            wrong = dict(now, build_id=alt["build_id"])
            rows.append(negative(out, "wrong-build", current, wrong, lock,
                                 "invalid or absent guest marker", 33, success_line(now)))
        hang = mode == "hang-test"
        reason = "timeout" if hang else ("unexpected exit 35" if status == 35
                                         else "invalid or absent guest marker")
        rows.append(negative(out, mode, bundle, alt, lock, reason, status,
                             success_line(alt) if hang else diagnostic, timeout=hang))
    guest.save(out / "matrix.json", {"commit": now["commit"], "expected_rejections": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("current", "previous", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        matrix(args.current, args.previous, args.out)
    except (OSError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"M0 NEGATIVES FAILED: {exc}")
