"""Run local HOST checks in one checkout, never a guest gate."""

from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    suites = (
        ("ARCH-01/LIC-01", root / "tools", ("test_build_identity.py", "test_build_m0.py", "test_inventory.py", "test_negative_m0.py", "test_verify_m0.py")),
        ("QA-01", root / "host/test",
         ("test_guest_run.py", "test_serial_verdict.py", "test_fixture_capture.py")),
        ("AI-02", root / "host/policy", ("test_policy.py",)),
        ("RES-01", root / "host/resource", ("test_governor.py",)),
    )
    for task, directory, required in suites:
        for test in required:
            if not (directory / test).is_file():
                raise SystemExit(f"Missing HOST suite: {directory / test}")
        print(f"HOST {task}", flush=True)
        subprocess.run(
            [sys.executable, "-B", "-W", "error::ResourceWarning", "-m",
             "unittest", "discover", "-s", str(directory), "-p", "test_*.py"],
            cwd=directory, check=True, timeout=30,
        )
    checker = root / "tools" / "check_inventory.py"
    subprocess.run([sys.executable, "-B", str(checker), "--lint"],
                   cwd=checker.parent, check=True, timeout=10)
    print("HOST checks only. No dependency approval or guest evidence.")


if __name__ == "__main__":
    main()
