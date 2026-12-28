"""Synthetic inventory mutations only. Nothing here approves a real dependency."""

import json
import unittest
from unittest.mock import patch

import check_inventory as gate


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(gate.INVENTORY.read_text(encoding="utf-8"),
                               object_pairs_hook=gate.unique_object)
        self.rows = self.data["components"]

    def test_scoped_gates(self):
        rows = gate.validate(self.data)
        for row in rows.values():
            row["status"] = "pending"
        self.assertEqual(gate.blockers(rows, "m0"), [
            "git", "limine", "limine-protocol", "ovmf-code", "ovmf-vars",
            "python", "qemu", "rust-core", "rust-toolchain", "xorriso"])
        common = {"git", "model-weights", "python", "rust-toolchain", "tokenizer"}
        self.assertEqual(set(gate.blockers(rows, "ai-llama")), common | {"llama.cpp"})
        self.assertEqual(set(gate.blockers(rows, "ai-candle")), common | {"candle"})

    def test_missing_or_unexpected_component(self):
        item = self.rows.pop("ovmf-vars")
        with self.assertRaises(ValueError):
            gate.validate(self.data)
        self.rows["replacement"] = item
        with self.assertRaises(ValueError):
            gate.validate(self.data)

    def test_duplicate_key_cannot_hide_a_decision(self):
        with self.assertRaises(ValueError):
            json.loads('{"status":"blocked","status":"approved"}',
                       object_pairs_hook=gate.unique_object)

    def test_bad_values_and_guest_scope(self):
        for field, value in [("status", "unknown"), ("pin", []), ("sha256", "abc"),
                             ("distribution", "guest-image"), ("upstream", "file:///x")]:
            with self.subTest(field=field), patch.dict(self.rows["python"], {field: value}):
                with self.assertRaises(ValueError):
                    gate.validate(self.data)

    def test_incomplete_approval(self):
        self.rows["qemu"].update(status="approved", license_path=None)
        with self.assertRaisesRegex(ValueError, "missing"):
            gate.validate(self.data)

    def test_owner_record_required_and_tampering_invalidates_it(self):
        name = "qemu"
        row = self.rows[name]
        other = self.rows["python"]
        for fixture in (row, other):
            fixture.update(dict.fromkeys(gate.EVIDENCE, "fixture"))
            fixture.update(status="approved", sha256="d" * 64, artifact_url="https://example.invalid/x")
        with patch.dict(gate.APPROVED_RECORDS, {"python": gate.fingerprint("python", other)}):
            gate.APPROVED_RECORDS.pop(name, None)
            with self.assertRaisesRegex(ValueError, "qemu: no matching"):
                gate.validate(self.data)
            gate.APPROVED_RECORDS[name] = gate.fingerprint(name, row)
            pending = gate.blockers(gate.validate(self.data), "m0")
            self.assertNotIn(name, pending)
            self.assertNotIn("python", pending)
            row["features"] = "changed"
            with self.assertRaisesRegex(ValueError, "qemu: no matching"):
                gate.validate(self.data)


if __name__ == "__main__":
    unittest.main()
