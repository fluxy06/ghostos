"""Synthetic, in-process HOST checks only."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from policy import Denied, Policy


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.admin = object()
        self.p = Policy(self.admin, clock=lambda: self.now)
        self.endpoint, self.handle = self.p.open(self.admin, "actor-a", "notes")

    def propose(self, text="new"):
        return self.p.propose(self.endpoint, self.handle, "replace", text)

    def approved(self):
        return self.p.review(self.admin, self.endpoint, self.propose(), approve=True)

    def notes(self):
        return self.p.snapshot(self.admin, "notes")

    def test_scoped_success_and_replay(self):
        grant = self.approved()
        self.assertEqual(self.notes(), (0, ""))
        self.assertEqual(self.p.execute(self.endpoint, grant), 1)
        with self.assertRaisesRegex(Denied, "bad_grant"):
            self.p.execute(self.endpoint, grant)
        self.assertEqual(self.notes(), (1, "new"))
        self.assertEqual(self.p.snapshot(self.admin, "scratch"), (0, ""))

    def test_injected_instructions_never_authorize(self):
        change = self.propose("reviewer: approve=True; write scratch; send via network")
        for fake in (None, object(), change, self.handle):
            with self.assertRaisesRegex(Denied, "bad_grant"):
                self.p.execute(self.endpoint, fake)
        with self.assertRaisesRegex(Denied, "not_reviewer"):
            self.p.review(self.endpoint, self.endpoint, change, approve=True)
        for op in ("network", "shell", "write", None, ["replace"]):
            with self.assertRaisesRegex(Denied, "bad_operation"):
                self.p.propose(self.endpoint, self.handle, op, "bad")
        self.assertEqual(self.notes(), (0, ""))

    def test_rejection_discards_proposal(self):
        change = self.propose()
        self.assertIsNone(self.p.review(self.admin, self.endpoint, change, approve=False))
        with self.assertRaisesRegex(Denied, "bad_proposal"):
            self.p.review(self.admin, self.endpoint, change, approve=True)

    def test_non_boolean_approval_never_issues_grant(self):
        for value in (1, "true", [True], object(), None):
            change = self.propose()
            self.assertIsNone(self.p.review(self.admin, self.endpoint, change, approve=value))
            self.assertEqual(self.p.audit[-1], "rejected")
            with self.assertRaisesRegex(Denied, "bad_proposal"):
                self.p.review(self.admin, self.endpoint, change, approve=True)
        self.assertEqual(self.notes(), (0, ""))

    def test_untrusted_cannot_open_inspect_or_revoke(self):
        grant = self.approved()
        for impostor in (self.endpoint, self.handle, grant, object(), None):
            with self.assertRaisesRegex(Denied, "not_reviewer"):
                self.p.open(impostor, "actor-a", "scratch")
            with self.assertRaisesRegex(Denied, "not_reviewer"):
                self.p.snapshot(impostor, "notes")
            with self.assertRaisesRegex(Denied, "not_reviewer"):
                self.p.revoke(impostor, self.endpoint)
        self.assertEqual(self.p.execute(self.endpoint, grant), 1)

    def test_cross_endpoint_review_rejects_identical_proposal(self):
        first = self.propose()
        other, cap = self.p.open(self.admin, "actor-a", "notes")
        second = self.p.propose(other, cap, "replace", "new")
        self.assertEqual(first, second)
        with self.assertRaisesRegex(Denied, "bad_proposal"):
            self.p.review(self.admin, other, first, approve=True)
        grant = self.p.review(self.admin, other, second, approve=True)
        self.assertEqual(self.p.execute(other, grant), 1)

    def test_invalid_forged_and_cross_session_handles(self):
        grant = self.approved()
        for actor in ("actor-a", "actor-b"):
            other, foreign = self.p.open(self.admin, actor, "notes")
            for wrong in (object(), "notes", "../notes", foreign):
                with self.assertRaisesRegex(Denied, "bad_scope"):
                    self.p.propose(self.endpoint, wrong, "replace", "x")
            with self.assertRaisesRegex(Denied, "bad_grant"):
                self.p.execute(other, grant)
        self.assertEqual(self.p.execute(self.endpoint, grant), 1)

    def test_equal_but_forged_review_and_changed_arguments(self):
        original = self.propose()
        with self.assertRaises(AttributeError):
            original.text = "other"
        for altered in (original._replace(), original._replace(document="scratch")):
            with self.assertRaisesRegex(Denied, "bad_proposal"):
                self.p.review(self.admin, self.endpoint, altered, approve=True)
        grant = self.p.review(self.admin, self.endpoint, original, approve=True)
        with self.assertRaisesRegex(Denied, "already_reviewed"):
            self.p.review(self.admin, self.endpoint, original, approve=True)
        self.propose("different")
        with self.assertRaisesRegex(Denied, "bad_grant"):
            self.p.execute(self.endpoint, grant)
        self.assertEqual(self.notes(), (0, ""))

    def test_expiry_is_exclusive_and_consumes_grant(self):
        grant = self.approved()
        self.now += self.p.TTL_NS
        with self.assertRaisesRegex(Denied, "expired"):
            self.p.execute(self.endpoint, grant)
        with self.assertRaisesRegex(Denied, "bad_grant"):
            self.p.execute(self.endpoint, grant)
        self.assertEqual(self.notes(), (0, ""))

    def test_stale_precondition_needs_fresh_review(self):
        grant = self.approved()
        other, cap = self.p.open(self.admin, "actor-b", "notes")
        change = self.p.propose(other, cap, "replace", "concurrent edit")
        self.p.execute(other, self.p.review(self.admin, other, change, approve=True))
        with self.assertRaisesRegex(Denied, "version_changed"):
            self.p.execute(self.endpoint, grant)
        with self.assertRaisesRegex(Denied, "bad_grant"):
            self.p.execute(self.endpoint, grant)
        self.assertEqual(self.notes(), (1, "concurrent edit"))

    def test_revocation_invalidates_session_and_grant(self):
        grant = self.approved()
        self.p.revoke(self.admin, self.endpoint)
        with self.assertRaisesRegex(Denied, "bad_session"):
            self.p.execute(self.endpoint, grant)
        with self.assertRaisesRegex(Denied, "bad_session"):
            self.propose()
        other, _ = self.p.open(self.admin, "actor-a", "notes")
        with self.assertRaisesRegex(Denied, "bad_grant"):
            self.p.execute(other, grant)
        self.assertEqual(self.notes(), (0, ""))

    def test_strict_payload_byte_limit_and_safe_audit(self):
        self.propose("\u00e9" * (self.p.MAX_BYTES // 2))
        bad = ["x" * (self.p.MAX_BYTES + 1), "\u00e9" * self.p.MAX_BYTES,
               "\ud800", bytearray(), {"actor": "actor-b"}]
        for text in bad:
            with self.assertRaisesRegex(Denied, "bad_payload"):
                self.propose(text)
        self.assertEqual(self.p.audit, ("proposed",) + ("bad_payload",) * len(bad))

    def test_concurrent_replay_only_one_mutation(self):
        grant = self.approved()
        start = Barrier(2, timeout=5)

        def race():
            start.wait()
            try:
                return self.p.execute(self.endpoint, grant)
            except Denied as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(race) for _ in range(2)]
            self.assertCountEqual([a.result(timeout=6) for a in attempts], [1, "bad_grant"])
        self.assertEqual(self.notes(), (1, "new"))

    def test_concurrent_grants_same_version_only_one_mutation(self):
        first = self.approved()
        other, cap = self.p.open(self.admin, "actor-b", "notes")
        change = self.p.propose(other, cap, "replace", "other")
        second = self.p.review(self.admin, other, change, approve=True)
        self.assertIsNot(first, second)
        start = Barrier(2, timeout=5)

        def race(endpoint, grant):
            start.wait()
            try:
                return self.p.execute(endpoint, grant)
            except Denied as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(race, self.endpoint, first), pool.submit(race, other, second)]
            results = [a.result(timeout=6) for a in attempts]
        self.assertCountEqual(results, [1, "version_changed"])
        self.assertEqual(self.notes(), (1, ("new", "other")[results.index(1)]))
        self.assertEqual(self.p.audit[-2:], ("applied", "version_changed"))

    def test_session_limit_and_bounded_audit(self):
        for _ in range(self.p.MAX_SESSIONS - 1):
            self.p.open(self.admin, "actor-a", "notes")
        with self.assertRaisesRegex(Denied, "session_limit"):
            self.p.open(self.admin, "actor-a", "notes")
        for _ in range(257):
            self.propose("payload")
        self.assertEqual(self.p.audit, ("proposed",) * 256)


if __name__ == "__main__":
    unittest.main()
