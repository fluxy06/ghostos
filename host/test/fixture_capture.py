"""QA-01 HOST experiment. Only the local, fixed Python producer may run."""

from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import time

from serial_verdict import DEADLINE_NS, MAX_SERIAL_BYTES, matches_boot


MAX_DIAGNOSTIC_BYTES = 64 * 1024
_PRODUCER = Path(__file__).resolve().with_name("synthetic_producer.py")


@dataclass(frozen=True)
class Capture:
    serial: bytes
    diagnostics: bytes
    exit_code: int
    elapsed_ns: int
    timed_out: bool
    truncated: bool

    def matches(self, expected_commit: str, expected_build_id: str) -> bool:
        diagnostic = self.diagnostics.upper()
        if b"PANIC" in diagnostic or b"BOOT_FAIL" in diagnostic:
            return False
        return matches_boot(
            self.serial, expected_commit=expected_commit, expected_build_id=expected_build_id,
            exit_code=self.exit_code, elapsed_ns=self.elapsed_ns,
            timed_out=self.timed_out, truncated=self.truncated,
        )


def _drain(stream, buf: bytearray, limit: int) -> None:
    while True:
        room = limit - len(buf)
        # One lookahead byte distinguishes exact-limit EOF from overflow.
        block = stream.read(min(room + 1, 16_384))
        if not block:
            return
        buf.extend(block[:room])
        if len(block) > room:
            raise OverflowError("fixture capture truncated")


def capture_fixture(scenario: str, *, deadline_ns: int = DEADLINE_NS) -> Capture:
    """Collect two bounded byte streams and wait for the owned child to exit."""
    scenarios = {
        "clean", "diagnostic_only", "late_failure", "wrong_exit", "at_limits",
        "stall", "closed_stall", "serial_flood", "diagnostic_flood",
    }
    if type(scenario) is not str or scenario not in scenarios:
        raise ValueError("unknown fixture")
    if type(deadline_ns) is not int or not 0 < deadline_ns <= DEADLINE_NS:
        raise ValueError("deadline must be in (0, 60 s]")
    serial, diagnostics = bytearray(), bytearray()
    timed_out = truncated = False
    cmd = [sys.executable, "-I", "-B", "-S", str(_PRODUCER), scenario]
    start = time.monotonic_ns()

    def remaining() -> float:
        return max(0, start + deadline_ns - time.monotonic_ns()) / 1e9

    # A blocking reader per pipe also works on Windows. The fixtures have no
    # descendants: reaping this one child closes both write ends unconditionally.
    with ThreadPoolExecutor(2, thread_name_prefix="qa-capture") as pool, subprocess.Popen(
        cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0
    ) as child:
        readers = []
        try:
            readers.append(pool.submit(_drain, child.stdout, serial, MAX_SERIAL_BYTES))
            readers.append(pool.submit(_drain, child.stderr, diagnostics, MAX_DIAGNOSTIC_BYTES))
            done, pending = wait(readers, timeout=remaining(), return_when=FIRST_EXCEPTION)
            if not any(f.exception() for f in done):
                if pending:
                    timed_out = True
                else:
                    # EOF alone is insufficient: the producer can still stall.
                    child.wait(timeout=remaining())
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            if child.poll() is None:
                child.kill()
            child.wait()
            wait(readers)

        for reader in readers:
            try:
                reader.result()
            except OverflowError:
                truncated = True

    elapsed = time.monotonic_ns() - start
    return Capture(bytes(serial), bytes(diagnostics), child.returncode,
                   elapsed, timed_out or elapsed >= deadline_ns, truncated)
