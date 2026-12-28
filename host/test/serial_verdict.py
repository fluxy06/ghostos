"""HOST-only verdict for a completed COM1 capture. Never starts a guest."""

import re

MAX_SERIAL_BYTES = 1 << 20
DEADLINE_NS = 60_000_000_000
SUCCESS_EXIT = 33


def matches_boot(
    log: bytes,
    *,
    expected_commit: str,
    expected_build_id: str,
    exit_code: int,
    elapsed_ns: int,
    timed_out: bool,
    truncated: bool,
) -> bool:
    """Check capture and process status against an independent host record."""
    if timed_out is not False or truncated is not False:
        return False
    if type(exit_code) is not int or exit_code != SUCCESS_EXIT:
        return False
    if type(elapsed_ns) is not int or not 0 <= elapsed_ns < DEADLINE_NS:
        return False
    if not isinstance(log, bytes) or len(log) > MAX_SERIAL_BYTES or not log.endswith(b"\n"):
        return False
    if not isinstance(expected_commit, str) or not re.fullmatch("[0-9a-f]{40}", expected_commit):
        return False
    if not isinstance(expected_build_id, str) or not re.fullmatch("[0-9a-f]{64}", expected_build_id):
        return False

    # Check the whole capture, including diagnostic lines after the marker.
    upper = log.upper()
    if b"BOOT_FAIL" in upper or b"PANIC" in upper or upper.count(b"BOOT_OK") != 1:
        return False

    # Only LF delimits records. bytes.splitlines() would also accept a bare CR.
    start = upper.index(b"BOOT_OK")
    if start and log[start - 1] != 0x0A:
        return False
    expected = f"BOOT_OK {expected_commit} {expected_build_id}".encode("ascii")
    return log.startswith((expected + b"\n", expected + b"\r\n"), start)
