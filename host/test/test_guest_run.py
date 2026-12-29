"""HOST-only regression tests for M0's external boot observer; never launch QEMU."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import guest_run as guest
import build_identity


def sha(data):
    return hashlib.sha256(data).hexdigest()


FIELDS = {key: sha(key.encode()) for key in build_identity.INPUTS}
FIELDS["test_mode"] = sha(b"normal")
IDENT = build_identity.identify("a" * 40, FIELDS)
RECORD = {"commit": IDENT.commit, "build_id": IDENT.build_id, "mode": "normal",
          "lock_sha256": guest.m0.digest(guest.m0.LOCK),
          "iso_sha256": sha(b"media"), "elf_sha256": sha(b"kernel")}
LINE = f"BOOT_OK {IDENT.commit} {IDENT.build_id}\n".encode()


class ColdBootTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.out = self.root / "evidence"
        self.manifest = self.root / "build.json"
        self.manifest.write_text(json.dumps(RECORD))
        (self.root / "inputs.txt").write_bytes(IDENT.manifest)
        self.iso = self.root / "ghostos.iso"
        self.iso.write_bytes(b"media")
        (self.root / "kernel.elf").write_bytes(b"kernel")
        self.tools = self.root / "tools"
        firmware = self.tools / "share/OVMF"
        firmware.mkdir(parents=True)
        self.template = firmware / "OVMF_VARS_4M.fd"
        self.template.write_bytes(b"blank")
        (firmware / "OVMF_CODE_4M.fd").write_bytes(b"code")
        (self.tools / "bin").mkdir()
        (self.tools / "bin/qemu-system-x86_64").write_bytes(b"emulator")
        self.lock = {"components": {
            name: {"files": {path.relative_to(self.root).as_posix(): guest.m0.digest(path)}}
            for name, path in (("ovmf-vars", self.template),
                               ("ovmf-code", firmware / "OVMF_CODE_4M.fd"),
                               ("qemu", self.tools / "bin/qemu-system-x86_64"))}}
        for name, value in (("PREFIX", self.root), ("U", self.tools)):
            setting = patch.object(guest.m0, name, value)
            setting.start()
            self.addCleanup(setting.stop)

    def series(self, fake, trials=1, no_media=False):
        with patch.object(guest, "capture", side_effect=fake):
            return guest.run_series(self.manifest, self.out, self.lock, trials, no_media, 10)

    def test_reject_inconsistent_but_well_formed_record(self):
        for key, value in (("commit", "d" * 40), ("build_id", "e" * 64),
                           ("mode", "panic-test"), ("lock_sha256", "9" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.manifest.write_text(json.dumps({**RECORD, key: value}))
                self.series([])
        self.assertFalse(self.out.exists())

    def test_reject_duplicate_input_even_if_unchanged(self):
        (self.root / "inputs.txt").write_bytes(IDENT.manifest * 2)
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            self.series([])

    def test_isolated_profile_for_live_com1(self):
        args = guest.guest_args(self.root, False)
        self.assertNotIn("-S", args)
        self.assertNotIn("-qmp", args)
        for option, value in (("-nic", "none"), ("-monitor", "none"),
                              ("-serial", "stdio"), ("-display", "none"),
                              ("-machine", "pc-q35-8.2,accel=tcg")):
            self.assertEqual(args[args.index(option) + 1], value)
        self.assertIn("spawn=deny", args[args.index("-sandbox") + 1])
        drives = [args[i + 1] for i, flag in enumerate(args) if flag == "-drive"]
        self.assertEqual(len(drives), 3)
        self.assertIn("readonly=on", drives[0])
        self.assertNotIn("readonly=on", drives[1])
        self.assertIn("readonly=on", drives[2])

    def test_twenty_disposable_var_stores_and_individual_logs(self):
        launches = []

        def observe(args, temp, deadline, expected):
            self.assertNotIn(temp, launches)
            launches.append(temp)
            self.assertEqual((temp / "vars.fd").read_bytes(), b"blank")
            (temp / "vars.fd").write_bytes(b"modified")
            self.assertEqual((temp / "fixture.iso").read_bytes(), b"media")
            self.assertIn(str(temp / "vars.fd"), " ".join(args))
            self.assertIn(str(temp / "fixture.iso"), " ".join(args))
            self.assertEqual(expected, LINE.rstrip(b"\n"))
            return guest.Result(serial=LINE, exit_code=33, elapsed_ns=100, marker_ns=len(launches))

        result = self.series(observe, trials=20)
        self.assertEqual(result["boot_successes"], 20)
        self.assertEqual(result["median_marker_ns"], 10.5)
        self.assertEqual(result["p95_marker_ns"], 19)
        self.assertEqual(self.template.read_bytes(), b"blank")
        self.assertTrue(all(not path.exists() for path in launches))
        self.assertEqual(len(list(self.out.glob("*/serial.log"))), 20)
        self.assertEqual(len(list(self.out.glob("*/stderr.log"))), 20)
        self.assertEqual(len(list(self.out.glob("*/trial.json"))), 20)

    def test_media_rechecked_before_every_launch(self):
        def replace_media(*args):
            self.iso.write_bytes(b"stale")
            return guest.Result(serial=LINE, exit_code=33, elapsed_ns=10, marker_ns=8)

        result = self.series(replace_media, trials=20)
        self.assertEqual(result["boot_successes"], 1)
        self.assertFalse(result["ok"])
        self.assertIn("ISO", result["failures"][0]["reason"])

    def test_stops_at_first_bad_id_no_retry(self):
        result = self.series([guest.Result(serial=LINE.replace(IDENT.build_id.encode(), b"c" * 64), exit_code=33,
                                           elapsed_ns=20)], trials=20)
        self.assertFalse(result["ok"])
        self.assertEqual(result["boot_successes"], 0)
        self.assertEqual(len(result["failures"]), 1)

    def test_rejects_reuse_of_output_directory(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            self.series([])

    def test_no_media_is_not_a_boot_even_with_firmware(self):
        def observe(args, temp, *rest):
            self.assertEqual(args.count("-drive"), 2)
            self.assertNotIn("fixturecd", " ".join(args))
            self.assertFalse((temp / "fixture.iso").exists())
            return guest.Result(serial=b"BdsDxe: No bootable option or device was found\n",
                                exit_code=-9, elapsed_ns=10 * guest.NS, timed_out=True)
        result = self.series(observe, no_media=True)
        self.assertEqual(result["boot_successes"], 0)
        self.assertTrue(result["control_ok"])

    def test_emulator_not_started_never_passes_negative(self):
        result = self.series([OSError("missing emulator")], no_media=True)
        self.assertFalse(result["control_ok"])
        self.assertFalse(result["ok"])

    def test_marker_after_unrelated_output_is_not_no_media_proof(self):
        result = self.series([guest.Result(serial=b"BdsDxe:\n" + LINE, exit_code=-9,
                                            elapsed_ns=10 * guest.NS, timed_out=True)],
                             no_media=True)
        self.assertFalse(result["control_ok"])

    def test_timeout_after_marker_preserves_raw_output_and_fails(self):
        result = self.series([guest.Result(serial=LINE, exit_code=-9, marker_ns=2,
                                            elapsed_ns=10 * guest.NS, timed_out=True)])
        self.assertFalse(result["ok"])
        self.assertEqual(next(self.out.glob("*/serial.log")).read_bytes(), LINE)
        self.assertIn("timeout", result["failures"][0]["reason"])

    def test_guest_requires_fresh_matching_firmware(self):
        self.template.write_bytes(b"old state")
        result = self.series([])
        self.assertIn("ovmf-vars drift", result["failures"][0]["reason"])

    def test_no_media_cannot_be_a_twenty_trial_series(self):
        with self.assertRaisesRegex(ValueError, "invalid series"):
            self.series([], trials=20, no_media=True)

    def test_wrong_elf_rejected_before_launch(self):
        (self.root / "kernel.elf").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "ELF hash mismatch"):
            self.series([])

    def test_full_timeout_no_firmware_is_not_a_control(self):
        result = self.series([guest.Result(serial=b"", exit_code=-9,
                                            elapsed_ns=10 * guest.NS, timed_out=True)],
                             no_media=True)
        self.assertFalse(result["control_ok"])

    def test_malformed_identity_never_runs(self):
        for value in ("0" * 64, "A" * 64, "aa", None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "invalid build_id"):
                self.manifest.write_text(json.dumps({**RECORD, "build_id": value}))
                self.series([])


class CaptureTests(unittest.TestCase):
    """Use a deterministic stream schedule rather than sleeping on subprocesses."""

    def replay(self, blocks, *, closed_stall=False):
        child = Mock(pid=73, returncode=33)
        child.poll.return_value = None if closed_stall else 33
        if closed_stall:
            child.wait.side_effect = [guest.subprocess.TimeoutExpired("blocked", 1), -9]
            child.kill.side_effect = lambda: setattr(child, "returncode", -9)
        sel = Mock()
        active = {}
        sel.register.side_effect = lambda pipe, _, data: active.update({pipe: data})
        sel.get_map.side_effect = lambda: active
        sel.unregister.side_effect = lambda pipe: active.pop(pipe)

        def ready(_):
            pipe = child.stdout if blocks[0][0] == "out" else child.stderr
            return [(Mock(fileobj=pipe, data=active[pipe], fd=2), 1)]

        sel.select.side_effect = ready

        def read(_, limit):
            payload = blocks.pop(0)[1]
            self.assertLessEqual(len(payload), limit)
            return payload

        with patch.object(guest.subprocess, "Popen", return_value=child), \
             patch.object(guest.selectors, "DefaultSelector") as selector, \
             patch.object(guest.time, "monotonic_ns", side_effect=range(1000)), \
             patch.object(guest.os, "read", side_effect=read):
            selector.return_value.__enter__.return_value = sel
            result = guest.capture(["mock"], Path(__file__).parent, guest.NS, LINE[:-1])
        child.stdout.close.assert_called_once()
        child.stderr.close.assert_called_once()
        self.assertEqual(child.wait.call_args.kwargs["timeout"], 2)
        return result

    def test_split_marker_at_crlf_boundary(self):
        result = self.replay([("out", LINE[:4]), ("out", LINE[4:-1] + b"\r"),
                              ("out", b"\n"), ("err", b""), ("out", b"")])
        self.assertGreater(result.marker_ns, 0)
        self.assertLessEqual(result.marker_ns, result.elapsed_ns)
        self.assertEqual(guest.failure(result, RECORD, False), "")

    def test_stderr_cannot_supply_a_marker(self):
        result = self.replay([("err", LINE), ("err", b""), ("out", b"")])
        self.assertIsNone(result.marker_ns)
        self.assertEqual(result.stderr, LINE)
        self.assertTrue(guest.failure(result, RECORD, False))

    def test_exact_limit_is_not_truncation(self):
        with patch.object(guest, "MAX_SERIAL_BYTES", len(LINE)):
            result = self.replay([("out", LINE), ("out", b""), ("err", b"")])
        self.assertFalse(result.truncated)

    def test_one_extra_byte_truncates(self):
        with patch.object(guest, "MAX_SERIAL_BYTES", len(LINE)):
            result = self.replay([("out", LINE), ("out", b"!")])
        self.assertTrue(result.truncated)
        self.assertEqual(result.serial, LINE)
        self.assertTrue(guest.failure(result, RECORD, False))

    def test_closed_pipes_do_not_bypass_exit_deadline(self):
        result = self.replay([("out", LINE), ("out", b""), ("err", b"")], closed_stall=True)
        self.assertTrue(result.timed_out)
        self.assertEqual(result.exit_code, -9)
        self.assertEqual(result.serial, LINE)
