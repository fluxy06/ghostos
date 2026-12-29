"""Synthetic negative checks for the local preflight; never launch a VM."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_m0 as m


class Pins(unittest.TestCase):
    def setUp(self):
        self.lock = m.load(m.LOCK)
        self.data = m.load(m.inventory.INVENTORY)
        self.rows = m.inventory.validate(self.data)

    def test_release_gate_is_independent(self):
        self.assertEqual(set(m.inventory.blockers(self.rows, "m0")), m.inventory.M0)
        self.rows["git"]["approval_ref"] = "not a decision"
        with self.assertRaisesRegex(ValueError, "verified is not approved"):
            m.inventory.validate(self.data)

    def test_lock_catalog_and_license_files(self):
        self.assertEqual(set(self.lock["components"]), m.inventory.M0)
        self.assertEqual(self.lock["ubuntu_index_sha256"], m.digest(m.PACKAGES))
        for name, spec in self.lock["components"].items():
            row = self.rows[name]
            self.assertEqual((row["pin"], row["artifact_url"], row["sha256"]),
                             (spec["pin"], spec["source"], spec["source_sha256"]))
            self.assertIn(row["license_path"], spec["files"])
            self.assertTrue(all(not Path(key).is_absolute() and ".." not in Path(key).parts
                                for key in spec["files"]))

    def test_lock_cannot_drop_or_inject_inputs(self):
        for section in ("trees", "components"):
            for extra in (False, True):
                lock = m.load(m.LOCK)
                if extra:
                    lock[section]["other"] = {}
                else:
                    lock[section].popitem()
                with self.subTest(section=section, extra=extra), self.assertRaises(ValueError):
                    m.verify_files(lock, self.rows, Path("unused"))

    def test_tree_drift_and_mismatched_pin(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for folder in self.lock["trees"]:
                directory = root / folder
                directory.mkdir()
                (directory / "sample").write_bytes(b"one")
                self.lock["trees"][folder] = m.tree_record(directory)
            item = root / m.RUST / "sample"
            item.write_bytes(b"two")
            with self.assertRaisesRegex(ValueError, "installation drift"):
                m.verify_files(self.lock, self.rows, root)
            item.write_bytes(b"one")
            first = next(iter(self.lock["components"]))
            with patch.dict(self.rows[first], pin="altered"), self.assertRaisesRegex(
                    ValueError, "inventory mismatch"):
                m.verify_files(self.lock, self.rows, root)


class Machine(unittest.TestCase):
    def setUp(self):
        self.expected = {"pflash0": ("code", True), "pflash1": ("vars", False),
                         "fixturecd": ("media", True)}
        self.info = {
            "query-status": {"status": "prelaunch", "running": False},
            "query-cpus-fast": [{}, {}],
            "query-memory-size-summary": {"base-memory": 2 << 30},
            "query-pci": [{"devices": [{"class_info": {"class": n}}
                                       for n in (262, 1536, 1537, 3077)]}],
            "query-rx-filter": [],
            "query-block": [{"device": name, "inserted": {
                "file": path, "drv": "raw", "backing_file_depth": 0, "ro": ro}}
                for name, (path, ro) in self.expected.items()],
        }

    def test_isolated_prelaunch_only(self):
        m.check_machine(self.info, self.expected)
        for key, value in (("query-status", {"status": "running", "running": True}),
                           ("query-rx-filter", [{}]), ("query-cpus-fast", [{}]),
                           ("query-block", self.info["query-block"] + [{}])):
            with self.subTest(key=key), patch.dict(self.info, {key: value}), self.assertRaises(ValueError):
                m.check_machine(self.info, self.expected)

    def test_unexpected_pci(self):
        self.info["query-pci"][0]["devices"].append({"class_info": {"class": 512}})
        with self.assertRaises(ValueError):
            m.check_machine(self.info, self.expected)

    def test_no_writable_image_or_readonly_vars_or_backing_file(self):
        for entry in self.info["query-block"]:
            item = entry["inserted"]
            for change in ({"ro": not item["ro"]}, {"backing_file_depth": 1},
                           {"file": "unexpected"}, {"drv": "qcow2"}):
                with self.subTest(change=change), patch.dict(item, change), self.assertRaises(ValueError):
                    m.check_machine(self.info, self.expected)


if __name__ == "__main__":
    unittest.main()
