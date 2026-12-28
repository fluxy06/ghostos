"""Synthetic HOST-only contract fixtures, not serial evidence from a guest."""

import unittest

from serial_verdict import matches_boot


COMMIT = "abcd" * 10
BUILD = "0123456789abcdef" * 4
MARKER = f"BOOT_OK {COMMIT} {BUILD}".encode("ascii")
LINE = MARKER + b"\n"


def evaluate(log=LINE, **changes):
    expected = dict(
        expected_commit=COMMIT,
        expected_build_id=BUILD,
        exit_code=33,
        elapsed_ns=1_000_000_000,
        timed_out=False,
        truncated=False,
    )
    return matches_boot(log, **(expected | changes))


class SerialVerdictTests(unittest.TestCase):
    def test_exact_lf_marker(self):
        self.assertTrue(evaluate())

    def test_exact_crlf_with_other_diagnostics(self):
        self.assertTrue(evaluate(b"firmware\r\n" + MARKER + b"\r\nready\n"))

    def test_missing_marker(self):
        for log in (b"", b"diagnostic\n"):
            with self.subTest(log=log):
                self.assertFalse(evaluate(log))

    def test_stale_commit(self):
        self.assertFalse(evaluate(expected_commit="b" * 40))

    def test_different_build_of_same_commit(self):
        self.assertFalse(evaluate(expected_build_id="a" * 64))

    def test_rejects_malformed_host_identity_even_if_marker_matches(self):
        for commit, build in (
            (COMMIT.upper(), BUILD), (COMMIT[:-1], BUILD), (COMMIT + "1", BUILD),
            (COMMIT, BUILD.upper()), (COMMIT, BUILD[:-1]), (COMMIT, BUILD + "0"),
            ("g" * 40, BUILD), (COMMIT, "z" * 64), (COMMIT, BUILD + "\n"),
        ):
            with self.subTest(commit=commit, build=build):
                log = f"BOOT_OK {commit} {build}\n".encode("ascii")
                self.assertFalse(evaluate(log, expected_commit=commit, expected_build_id=build))

    def test_malformed_or_embedded_marker(self):
        for log in (
            b" " + LINE, b"echo " + LINE, MARKER + b" \n", MARKER + b"\r\r\n",
            MARKER, MARKER + b"\r", b"\x00" + LINE, b"\v" + LINE, b"x\r" + LINE,
            LINE.replace(b" ", b"\t"), LINE.replace(b" ", b"  "),
            LINE.lower(), LINE.replace(b"OK", b"OK\xff"),
        ):
            with self.subTest(log=log):
                self.assertFalse(evaluate(log))

    def test_exact_marker_cannot_mask_another_marker(self):
        for extra in (LINE, LINE.lower(), b"BOOT_OK\n", b"echo " + LINE, MARKER + b" \n",
                      LINE.replace(COMMIT.encode(), b"a" * 40)):
            with self.subTest(extra=extra):
                self.assertFalse(evaluate(extra + LINE))

    def test_contradictory_diagnostic_before_or_after_success(self):
        for error in (b"PANIC: stack\n", b"BOOT_FAIL map\r\n", b"panic: stack\n"):
            with self.subTest(error=error):
                self.assertFalse(evaluate(error + LINE))
                self.assertFalse(evaluate(LINE + error))

    def test_incomplete_capture_after_success(self):
        self.assertFalse(evaluate(truncated=True))
        self.assertFalse(evaluate(LINE + b"partial"))

    def test_size_boundary(self):
        padding = b"." * ((1 << 20) - len(LINE) - 1) + b"\n"
        self.assertTrue(evaluate(padding + LINE))
        self.assertFalse(evaluate(b"." + padding + LINE))

    def test_no_success_on_failure_or_missing_exit(self):
        for code in (35, 0, 1, -1, None):
            with self.subTest(code=code):
                self.assertFalse(evaluate(exit_code=code))

    def test_timeout_after_success(self):
        self.assertFalse(evaluate(timed_out=True))

    def test_monotonic_deadline(self):
        self.assertTrue(evaluate(elapsed_ns=59_999_999_999))
        for duration in (-1, 60_000_000_000, 60_000_000_001):
            with self.subTest(duration=duration):
                self.assertFalse(evaluate(elapsed_ns=duration))

    def test_unknown_capture_status_is_not_success(self):
        for key in ("elapsed_ns", "timed_out", "truncated"):
            with self.subTest(key=key):
                self.assertFalse(evaluate(**{key: None}))
