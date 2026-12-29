"""Regression checks for the negative oracle; no QEMU or guest is launched."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import negative_m0 as n


class RejectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.record = {"commit": "a" * 40, "build_id": "b" * 64}

    def reject(self, case, reason, status, marker):
        return n.negative(self.root, case, self.root, self.record, {}, reason, status, marker)

    def test_expected_prelaunch_error_is_evidence(self):
        with patch.object(n.guest, "prepare", side_effect=ValueError("ISO hash mismatch")), \
                patch.object(n.guest, "capture") as capture:
            row = self.reject("stale-media", "ISO hash mismatch", None, None)
            self.assertIsNone(row["exit_code"])
            capture.assert_not_called()

    def test_unrelated_error_is_not_a_stale_image(self):
        with patch.object(n.guest, "prepare", side_effect=OSError("cannot read file")), \
                self.assertRaises(ValueError):
            self.reject("stale-media", "ISO hash mismatch", None, None)

    def test_missing_guest_diagnostic_fails_even_with_right_exit(self):
        failure = n.guest.Result(serial=b"BOOT_FAIL map\n", pid=42, exit_code=35,
                                 elapsed_ns=1000)
        with patch.object(n.guest, "prepare", return_value={}), \
                patch.object(n.guest, "capture", return_value=failure):
            self.reject("map", "unexpected exit 35", 35, b"BOOT_FAIL map")
            with self.assertRaises(ValueError):
                self.reject("panic", "unexpected exit 35", 35, b"PANIC rust")
