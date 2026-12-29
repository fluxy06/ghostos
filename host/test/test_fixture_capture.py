"""HOST process lifecycle checks using only the controlled Python producer."""

import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

import synthetic_producer
from fixture_capture import capture_fixture


COMMIT = "abcd" * 10
BUILD = "0123456789abcdef" * 4
LINE = f"BOOT_OK {COMMIT} {BUILD}\n".encode("ascii")


class FixtureCaptureTests(unittest.TestCase):
    def test_clean_result_keeps_serial_and_diagnostics_separate(self):
        result = capture_fixture("clean")
        self.assertEqual(result.serial, LINE)
        self.assertEqual(result.diagnostics, b"fixture diagnostic\n")
        self.assertEqual(result.exit_code, 33)
        self.assertTrue(result.matches(COMMIT, BUILD))

    def test_same_fixture_cannot_decide_expected_identity(self):
        result = capture_fixture("clean")
        self.assertFalse(result.matches("f" * 40, BUILD))
        self.assertFalse(result.matches(COMMIT, "f" * 64))

    def test_stderr_cannot_supply_a_missing_marker(self):
        result = capture_fixture("diagnostic_only")
        self.assertEqual(result.diagnostics, LINE)
        self.assertFalse(result.matches(COMMIT, BUILD))

    def test_late_failure_diagnostic_rejects_success(self):
        result = capture_fixture("late_failure")
        self.assertEqual(result.serial, LINE)
        self.assertIn(b"PANIC", result.diagnostics)
        self.assertFalse(result.matches(COMMIT, BUILD))

    def test_wrong_exit_after_success(self):
        result = capture_fixture("wrong_exit")
        self.assertEqual(result.serial, LINE)
        self.assertEqual(result.exit_code, 35)
        self.assertFalse(result.matches(COMMIT, BUILD))

    def test_both_streams_exactly_at_limit(self):
        result = capture_fixture("at_limits")
        self.assertEqual(len(result.serial), 1 << 20)
        self.assertEqual(len(result.diagnostics), 64 << 10)
        self.assertTrue(result.matches(COMMIT, BUILD))

    def test_safety_stop_is_never_a_success_exit(self):
        for scenario in ("stall", "closed_stall"):
            with (
                self.subTest(scenario=scenario),
                patch("synthetic_producer.sys"),
                patch("synthetic_producer.time"),
                patch("synthetic_producer.os") as os_fixture,
            ):
                synthetic_producer.produce(scenario)
                os_fixture._exit.assert_called_once_with(124)

    def test_timeout_and_reaping_after_marker_even_when_pipes_closed(self):
        for scenario in ("stall", "closed_stall"):
            with self.subTest(scenario=scenario):
                # Windows process startup can exceed a second under load.
                # Still reap well before the fixture safety stop at 8 s.
                budget = 3_000_000_000 if sys.platform == "win32" else 1_000_000_000
                result = self.capture_and_check_cleanup(scenario, budget)
                self.assertEqual(result.serial, LINE)
                self.assertTrue(result.timed_out)
                self.assertLess(result.elapsed_ns, 5_000_000_000)
                self.assertFalse(result.matches(COMMIT, BUILD))

    def test_either_overflow_aborts_before_deadline_and_reaps(self):
        for scenario, stream, cap in (
            ("serial_flood", "serial", 1 << 20),
            ("diagnostic_flood", "diagnostics", 64 << 10),
        ):
            with self.subTest(scenario=scenario):
                result = self.capture_and_check_cleanup(scenario, 5_000_000_000)
                self.assertEqual(len(getattr(result, stream)), cap)
                self.assertTrue(result.truncated)
                self.assertFalse(result.timed_out)
                self.assertFalse(result.matches(COMMIT, BUILD))

    def capture_and_check_cleanup(self, scenario, deadline_ns):
        children = []
        popen = subprocess.Popen

        def observe(*args, **kwargs):
            child = popen(*args, **kwargs)
            children.append(child)
            return child

        before = set(threading.enumerate())
        with patch("fixture_capture.subprocess.Popen", side_effect=observe):
            result = capture_fixture(scenario, deadline_ns=deadline_ns)
        self.assertEqual(len(children), 1)
        child = children[0]
        self.assertIsNotNone(child.returncode)
        self.assertEqual(result.exit_code, child.returncode)
        self.assertTrue(child.stdout.closed and child.stderr.closed)
        self.assertFalse([t for t in set(threading.enumerate()) - before
                          if t.name.startswith("qa-capture")])
        return result

    def test_unrecognized_scenario_or_invalid_deadline_never_launches(self):
        with patch("fixture_capture.subprocess.Popen") as popen:
            with self.assertRaises(ValueError):
                capture_fixture("arbitrary")
            for ns in (0, -1, True, 3.5, 60_000_000_001):
                with self.subTest(ns=ns), self.assertRaises(ValueError):
                    capture_fixture("clean", deadline_ns=ns)
            popen.assert_not_called()
