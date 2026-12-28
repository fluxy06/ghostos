"""Synthetic fixtures only. No project commit, kernel, or image is manufactured."""

from hashlib import sha256
from io import BytesIO, StringIO
import unittest

from build_identity import INPUTS, identify, stream_digest, verify_media


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.commit = "1234abcd" * 5
        self.fields = {key: sha256(key.encode()).hexdigest() for key in INPUTS}

    def test_explicit_canonical_bytes(self):
        # Fix the independent on-wire order; input iteration order is irrelevant.
        keys = ("boot_config build_flags cargo cargo_lock iso_builder iso_flags "
                "limine_efi limine_protocol linker linker_script rustc "
                "source_commit target_core test_mode").split()
        fields = self.fields | {"source_commit": sha256(self.commit.encode()).hexdigest()}
        expected = b"".join(k.encode() + b"=" + fields[k].encode() + b"\n" for k in keys)
        actual = identify(self.commit, dict(reversed(self.fields.items())))
        self.assertEqual(actual.manifest, expected)
        self.assertEqual(actual.build_id, sha256(expected).hexdigest())
        self.fields.clear()
        self.assertEqual(actual.manifest, expected)

    def test_changed_input_or_commit_changes_identity(self):
        before = identify(self.commit, self.fields).build_id
        for key in INPUTS:
            with self.subTest(key=key):
                changed = self.fields | {key: sha256(b"different").hexdigest()}
                self.assertNotEqual(identify(self.commit, changed).build_id, before)
        self.assertNotEqual(identify("b" * 40, self.fields).build_id, before)

    def test_null_short_or_malformed_commit(self):
        for bad in (None, "0" * 40, "a" * 7, self.commit.upper(), self.commit + "\n"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                identify(bad, self.fields)

    def test_required_fields_and_no_output_cycle(self):
        for key in INPUTS:
            with self.subTest(key=key), self.assertRaises(ValueError):
                identify(self.commit, {k: v for k, v in self.fields.items() if k != key})
        for extra in ("iso", "elf", "timestamp", "source_commit", "test_mode\n"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                identify(self.commit, self.fields | {extra: "a" * 64})

    def test_bad_digest_rejected(self):
        for bad in (None, "0" * 64, "a" * 63, "Z" * 64, "a" * 64 + "\n",
                    sha256(b"").hexdigest()):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                identify(self.commit, self.fields | {"cargo": bad})

    def test_stream_and_exact_media(self):
        raw = bytes(range(256)) * 513
        digest = sha256(raw).hexdigest()
        self.assertEqual(stream_digest(BytesIO(raw)), digest)
        verify_media(BytesIO(raw), digest)
        for different in (raw[:-1], raw + b"\0", b""):
            with self.assertRaises(ValueError):
                verify_media(BytesIO(different), digest)

    def test_cannot_verify_only_a_matching_suffix(self):
        body = b"expected bytes"
        digest = sha256(body).hexdigest()
        altered = BytesIO(b"prefix" + body)
        altered.seek(6)
        with self.assertRaisesRegex(ValueError, "media mismatch"):
            verify_media(altered, digest)
        intact = BytesIO(body)
        intact.seek(3)
        verify_media(intact, digest)
        self.assertEqual(intact.tell(), 0)

    def test_nonseekable_media_rejected(self):
        class Pipe(BytesIO):
            def seekable(self):
                return False

        with self.assertRaisesRegex(ValueError, "start of media"):
            verify_media(Pipe(b"abc"), sha256(b"abc").hexdigest())

    def test_empty_or_invalid_stream_rejected(self):
        for bad in (BytesIO(), StringIO("abc")):
            with self.assertRaises(ValueError):
                stream_digest(bad)
        with self.assertRaises(ValueError):
            verify_media(BytesIO(b"abc"), "not a digest")
