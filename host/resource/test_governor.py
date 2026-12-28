"""HOST simulations only; no OS telemetry, controller, worker or VM."""

import unittest
from dataclasses import replace
from itertools import product

from governor import Sample, Work, decide


BUSY = Work(100, 100, 100, 100)
IDLE = Work(0, 0, 0, 0)
LEVELS = ((60, "low", 15), (75, "high", 10), (90, "critical", 5))


class GovernorTests(unittest.TestCase):
    def test_hysteresis_at_both_boundaries(self):
        level = "low"
        for pct, expected in [(74, "low"), (75, "high"), (74, "high"), (66, "high"),
                              (65, "low"), (89, "high"), (90, "critical"),
                              (89, "critical"), (81, "critical"), (80, "high"),
                              (81, "high"), (65, "low")]:
            level = decide(level, Sample(pct, IDLE)).pressure
            self.assertEqual(level, expected, pct)

    def test_large_pressure_changes_skip_intermediate_level(self):
        self.assertEqual(decide("low", Sample(100, IDLE)).pressure, "critical")
        self.assertEqual(decide("critical", Sample(0, IDLE)).pressure, "low")

    def test_bounded_work_conserving_allocations_and_minimum_progress(self):
        for pct, level, cap in LEVELS:
            for amounts in product((0, 1, 25, 100), repeat=4):
                demand = Work(*amounts)
                decision = decide("low", Sample(pct, demand))
                self.assertEqual(decision.pressure, level)
                cpu = decision.cpu
                self.assertEqual(sum(cpu), min(100, sum(amounts[:3]) + min(cap, demand.vm)))
                self.assertLessEqual(cpu.vm, cap)
                for grant, request in zip(cpu, demand):
                    self.assertLessEqual(grant, request)
                    self.assertGreaterEqual(grant, min(request, 1))

    def test_aggregate_vm_quota_even_without_competition(self):
        for pct, _, cap in LEVELS:
            self.assertEqual(decide("low", Sample(pct, Work(0, 0, 0, 100))).cpu,
                             Work(0, 0, 0, cap))

    def test_hidden_user_work_not_demoted_or_starved(self):
        previous = "low"
        for pct in [60, 75, 90, 85, 70] * 20:
            visible = Sample(pct, BUSY)
            current = decide(previous, replace(visible, user_hidden=True))
            self.assertEqual(current, decide(previous, visible))
            self.assertGreater(current.cpu.foreground, current.cpu.user)
            self.assertGreater(current.cpu.user, current.cpu.background)
            self.assertGreater(min(current.cpu), 0)
            previous = current.pressure

    def test_ai_unload_requires_idle_pressure_and_explicit_grant(self):
        for pct, level, _ in LEVELS:
            for state, grant in product(("idle", "active", "absent"), (True, False)):
                sample = Sample(pct, BUSY, ai_state=state, unload_grant=grant)
                self.assertEqual(decide("low", sample).unload_idle_ai,
                                 state == "idle" and grant and level != "low")

    def test_replay_does_not_depend_on_other_decisions(self):
        sample = Sample(70, BUSY, True, "idle", True)
        first = decide("high", sample)
        self.assertTrue(first.unload_idle_ai)
        self.assertFalse(decide("low", sample).unload_idle_ai)
        self.assertEqual(decide("high", sample), first)

    def test_invalid_inputs_are_rejected(self):
        valid = Sample(50, BUSY)
        for changes in (dict(used_pct=101), dict(used_pct=-1), dict(used_pct=True),
                        dict(demand=tuple(BUSY)), dict(demand=Work(-1, 0, 0, 0)),
                        dict(demand=Work(0, 0, 0, 101)), dict(demand=Work(1.0, 0, 0, 0)),
                        dict(ai_state="unknown"), dict(user_hidden=0), dict(unload_grant=1)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decide("low", replace(valid, **changes))
        with self.assertRaises(ValueError):
            decide("unknown", valid)
        with self.assertRaises(ValueError):
            decide("low", None)
