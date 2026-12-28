"""Run local HOST checks across the kickoff worktrees, never a guest gate."""

from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    siblings = root.parent / "ghostos-wt"
    suites = (
        ("ARCH-01", root / "tools", ("test_build_identity.py",)),
        ("QA-01", siblings / "QA-01/host/test",
         ("test_serial_verdict.py", "test_fixture_capture.py")),
        ("AI-02", siblings / "AI-02/host/policy", ("test_policy.py",)),
        ("RES-01", siblings / "RES-01/host/resource", ("test_governor.py",)),
        ("LIC-01", siblings / "LIC-01/tools", ("test_inventory.py",)),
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
    checker = siblings / "LIC-01" / "tools" / "check_inventory.py"
    subprocess.run([sys.executable, "-B", str(checker), "--lint"],
                   cwd=checker.parent, check=True, timeout=10)
    print("HOST checks only. No dependency approval or guest evidence.")


if __name__ == "__main__":
    main()
