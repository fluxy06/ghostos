"""Fixed HOST process fixtures. No guest launch and no output files."""

import os
import sys
import time


LINE = b"BOOT_OK " + b"abcd" * 10 + b" " + b"0123456789abcdef" * 4 + b"\n"


def produce(scenario: str) -> int:
    out, err = sys.stdout.buffer, sys.stderr.buffer
    if scenario == "diagnostic_only":
        err.write(LINE)
        return 33
    if scenario == "at_limits":
        err.write(b"." * (64 << 10))
        out.write(b"." * ((1 << 20) - len(LINE) - 1) + b"\n" + LINE)
        return 33

    out.write(LINE)
    out.flush()
    if scenario == "clean":
        err.write(b"fixture diagnostic\n")
        return 33
    if scenario == "wrong_exit":
        return 35
    if scenario == "late_failure":
        err.write(b"PANIC fixture\n")
        return 33
    if scenario == "serial_flood":
        out.write(b"x" * ((1 << 20) - len(LINE) + 1))
        out.flush()
    elif scenario == "diagnostic_flood":
        err.write(b"x" * ((64 << 10) + 1))
        err.flush()
    elif scenario == "closed_stall":
        os.close(1)
        os.close(2)
    elif scenario != "stall":
        return 2
    # Fixed safety stop even if the host monitor regresses or exits unexpectedly.
    time.sleep(8)
    os._exit(124)  # Fixture safety stop, never a successful run.


if __name__ == "__main__":
    sys.exit(produce(sys.argv[1]))
