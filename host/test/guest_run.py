"""M0 offline cold boots. Linux-only execution; no installation or release gate."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "tools")]
from serial_verdict import MAX_SERIAL_BYTES, SUCCESS_EXIT, matches_boot
import verify_m0 as m0

STDERR_LIMIT = 65536
KILLED = -9  # Linux subprocess status after our SIGKILL
NS = 1_000_000_000


def guest_args(temp, no_media):
    """Reuse the checked preflight machine; COM1, not QMP, owns stdout."""
    args = list(map(str, m0.machine_args(temp, temp / "fixture.iso", temp / "vars.fd")))
    args.remove("-S")
    qmp = args.index("-qmp")
    m0.require(args[qmp + 1] == "stdio", "unexpected QMP profile")
    del args[qmp:qmp + 2]
    args[args.index("-serial") + 1] = "stdio"
    if no_media:
        m0.require(args[-4] == "-drive" and "id=fixturecd," in args[-3]
                   and args[-2] == "-device" and args[-1].startswith("ide-cd,"),
                   "unexpected optical profile")
        del args[-4:]
        m0.require(args.count("-drive") == 2, "unexpected drive in no-media control")
    return args


@dataclass
class Result:
    serial: bytes = b""
    stderr: bytes = b""
    pid: int | None = None
    exit_code: int | None = None
    marker_ns: int | None = None
    elapsed_ns: int | None = None
    timed_out: bool = False
    truncated: bool = False
    error: str = ""


def capture(args, temp, deadline_ns, expected):
    """Bound each pipe independently. Include spawn, EOF and child exit in one budget."""
    result = Result()
    serial, diagnostics = bytearray(), bytearray()
    start = time.monotonic_ns()

    def remaining():
        return max(0, start + deadline_ns - time.monotonic_ns()) / NS

    child = subprocess.Popen(args, cwd=temp, env=m0.environment(temp),
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, bufsize=0)
    result.pid = child.pid
    try:
        with selectors.DefaultSelector() as streams:
            streams.register(child.stdout, selectors.EVENT_READ, (serial, MAX_SERIAL_BYTES))
            streams.register(child.stderr, selectors.EVENT_READ, (diagnostics, STDERR_LIMIT))
            while streams.get_map() and not result.truncated:
                if not remaining():
                    result.timed_out = True
                    break
                for key, _ in streams.select(remaining()):
                    buf, limit = key.data
                    room = limit - len(buf)
                    block = os.read(key.fd, min(room + 1, 16384))
                    if not block:
                        streams.unregister(key.fileobj)
                        continue
                    offset = max(0, len(buf) - len(expected) - 1)
                    buf.extend(block[:room])
                    if buf is serial and result.marker_ns is None:
                        if expected + b"\n" in buf[offset:] or expected + b"\r\n" in buf[offset:]:
                            result.marker_ns = time.monotonic_ns() - start
                    if len(block) > room:
                        result.truncated = True
                        break
            if not (result.timed_out or result.truncated):
                child.wait(timeout=remaining())
    except subprocess.TimeoutExpired:
        result.timed_out = True
    except OSError as exc:
        result.error = str(exc)
    finally:
        try:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired) as exc:
            result.error = f"child cleanup failed: {exc}"
        child.stdout.close()
        child.stderr.close()
    result.elapsed_ns = time.monotonic_ns() - start
    result.timed_out |= result.elapsed_ns >= deadline_ns
    result.serial, result.stderr, result.exit_code = bytes(serial), bytes(diagnostics), child.returncode
    return result


def failure(result, record, no_media):
    if result.error:
        return result.error
    if result.truncated:
        return "capture truncated"
    if result.stderr.strip():
        return "emulator diagnostics on stderr"
    if no_media:
        # A failed exec or empty timeout is not evidence that firmware ran.
        log = result.serial.upper()
        if any(word in log for word in (b"BOOT_OK", b"BOOT_FAIL", b"PANIC")):
            return "unexpected guest marker without media"
        if not (result.timed_out and result.exit_code == KILLED and
                any(word in log for word in (b"BDSDXE:", b"UEFI INTERACTIVE SHELL",
                                             b"NO BOOTABLE OPTION", b"UEFI FIRMWARE"))):
            return "no confirmed firmware wait without media"
        return ""
    if result.timed_out:
        return "timeout"
    if result.exit_code != SUCCESS_EXIT:
        return f"unexpected exit {result.exit_code}"
    if not matches_boot(result.serial, expected_commit=record["commit"],
                        expected_build_id=record["build_id"], exit_code=result.exit_code,
                        elapsed_ns=result.elapsed_ns, timed_out=result.timed_out,
                        truncated=result.truncated) or result.marker_ns is None:
        return "invalid or absent guest marker"
    return ""


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


def trusted_file(path):
    m0.require(path.is_file() and not path.is_symlink() and path.stat().st_size,
               f"not a regular nonempty input: {path}")
    return path


def prepare(temp, bundle, record, lock, no_media):
    """Only private, checked files appear in the VM other than the pinned CODE."""
    info = {}
    for component, relative in (("qemu", "bin/qemu-system-x86_64"),
                                ("ovmf-code", "share/OVMF/OVMF_CODE_4M.fd"),
                                ("ovmf-vars", "share/OVMF/OVMF_VARS_4M.fd")):
        path = m0.U / relative
        expected = lock["components"][component]["files"][path.relative_to(m0.PREFIX).as_posix()]
        if component == "ovmf-vars":
            path = Path(shutil.copyfile(trusted_file(path), temp / "vars.fd"))
        m0.require(m0.digest(trusted_file(path)) == expected, f"{component} drift")
        info[component + "_sha256"] = expected
    if not no_media:
        media = temp / "fixture.iso"
        shutil.copyfile(trusted_file(bundle / "ghostos.iso"), media)
        m0.require(m0.digest(media) == record["iso_sha256"], "ISO hash mismatch")
        if sys.platform == "linux":
            media.chmod(0o400)
        info["iso_sha256"] = record["iso_sha256"]
    return info


def trial(directory, bundle, record, lock, no_media, timeout):
    directory.mkdir()
    info = {"run_id": directory.name, "no_media": no_media, "timeout_s": timeout}
    result = Result()
    try:
        with tempfile.TemporaryDirectory(prefix="ghostos-trial-",
                                         dir="/tmp" if sys.platform == "linux" else None) as name:
            temp = Path(name)
            info.update(prepare(temp, bundle, record, lock, no_media))
            expected = f"BOOT_OK {record['commit']} {record['build_id']}".encode("ascii")
            info["argv"] = guest_args(temp, no_media)
            info["start_utc"] = datetime.now(timezone.utc).isoformat()
            result = capture(info["argv"], temp, timeout * NS, expected)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        result.error = str(exc)
    for name, raw in (("serial", result.serial), ("stderr", result.stderr)):
        path = directory / (name + ".log")
        path.write_bytes(raw)
        info[name + "_sha256"] = m0.digest(path)
    info.update({k: v for k, v in vars(result).items() if k not in ("serial", "stderr")})
    info["reason"] = failure(result, record, no_media)
    info["boot_ok"] = not no_media and not info["reason"]
    save(directory / "trial.json", info)
    return info


def check_manifest(manifest, trials):
    """Check that the host package matches the canonical input record and tool lock."""
    import build_identity
    from hashlib import sha256
    record = m0.load(trusted_file(manifest))
    m0.require(isinstance(record, dict) and record["lock_sha256"] == m0.digest(m0.LOCK),
               "manifest does not match local tool lock")
    for field in ("commit", "build_id", "iso_sha256", "elf_sha256"):
        width = 40 if field == "commit" else 64
        value = record.get(field)
        m0.require(type(value) is str and re.fullmatch("[0-9a-f]{%d}" % width, value)
                   and value != "0" * width, f"invalid {field}")
    mode = record["mode"]
    m0.require(mode in ("normal", "panic-test", "bad-map-test", "silent-test", "hang-test")
               and (trials != 20 or mode == "normal"), "invalid series mode")
    raw = trusted_file(manifest.parent / "inputs.txt").read_bytes()
    fields = m0.inventory.unique_object(line.split("=", 1) for line in raw.decode("ascii").splitlines())
    fields.pop("source_commit")
    ident = build_identity.identify(record["commit"], fields)
    m0.require(ident.manifest == raw and ident.build_id == record["build_id"]
               and fields["test_mode"] == sha256(mode.encode("ascii")).hexdigest(),
               "inconsistent input manifest")
    m0.require(m0.digest(trusted_file(manifest.parent / "kernel.elf")) == record["elf_sha256"],
               "ELF hash mismatch")
    return record


def run_series(manifest, out, lock, trials, no_media, timeout):
    m0.require(trials in (1, 20) and (not no_media or trials == 1), "invalid series")
    m0.require(1 <= timeout <= 60, "timeout outside 1..60 seconds")
    record = check_manifest(manifest, trials)
    bundle = manifest.parent
    out.mkdir(parents=True, exist_ok=False)
    save(out / "build.json", record)
    summary = {"requested": trials, "no_media": no_media, "boot_successes": 0,
               "failures": [], "kernel": platform.release(),
               "host": platform.system(), "lock_sha256": m0.digest(m0.LOCK)}
    markers = []
    for index in range(1, trials + 1):
        info = trial(out / f"trial-{index:02}", bundle, record, lock, no_media, timeout)
        if info["reason"]:
            summary["failures"].append({"run_id": info["run_id"], "reason": info["reason"]})
            break
        if info["boot_ok"]:
            markers.append(info["marker_ns"])
    summary["boot_successes"] = len(markers)
    summary["control_ok"] = no_media and not summary["failures"]
    summary["ok"] = summary["control_ok"] or len(markers) == trials
    if len(markers) == trials:
        summary["median_marker_ns"] = statistics.median(markers)
        summary["p95_marker_ns"] = sorted(markers)[math.ceil(len(markers) * 0.95) - 1]
    save(out / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--trials", type=int, choices=(1, 20), default=1)
    parser.add_argument("--no-media", action="store_true")
    parser.add_argument("--timeout", type=int, default=60, help="seconds, range 1..60")
    args = parser.parse_args()
    m0.require(sys.platform == "linux" and os.geteuid() != 0, "use a normal WSL Ubuntu user")
    m0.require(args.out.is_absolute() and args.manifest.is_absolute(), "use absolute paths")
    m0.require(not any(args.out.resolve().is_relative_to(root.resolve())
                       for root in (m0.ROOT, m0.PREFIX)), "keep results outside source and tool trees")
    summary = run_series(args.manifest, args.out, m0.check_lock(),
                         args.trials, args.no_media, args.timeout)
    print(json.dumps(summary, indent=2))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"M0 RUN FAILED: {exc}")
