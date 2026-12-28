"""RES-01: deterministic HOST policy for synthetic inputs only."""

from dataclasses import dataclass
from typing import NamedTuple


class Work(NamedTuple):
    foreground: int
    user: int
    background: int
    vm: int


# Per-round weights and aggregate VM ceiling, in synthetic CPU units.
PROFILES = {
    "low": (Work(5, 3, 2, 1), 15),
    "high": (Work(6, 3, 1, 1), 10),
    "critical": (Work(7, 3, 1, 1), 5),
}
BUDGET = 100


def _allocate(level, demand):
    weights, vm_limit = PROFILES[level]
    limits = demand._replace(vm=min(demand.vm, vm_limit))
    given = [0] * len(limits)
    left = BUDGET
    while left:
        before = left
        for i, weight in enumerate(weights):
            grant = min(left, weight, limits[i] - given[i])
            given[i] += grant
            left -= grant
        if left == before:
            break
    return Work(*given)


def _pressure(previous, used):
    if used >= 90 or (previous == "critical" and used > 80):
        return "critical"
    if used >= 75 or (previous != "low" and used > 65):
        return "high"
    return "low"


@dataclass(frozen=True)
class Sample:
    used_pct: int
    demand: Work
    user_hidden: bool = False
    ai_state: str = "absent"
    unload_grant: bool = False


class Decision(NamedTuple):
    pressure: str
    cpu: Work
    unload_idle_ai: bool


def decide(previous: str, sample: Sample) -> Decision:
    """One synthetic tick. Visibility is deliberately not a scheduling input."""
    if type(previous) is not str or previous not in PROFILES:
        raise ValueError("invalid previous pressure")
    if type(sample) is not Sample or type(sample.demand) is not Work:
        raise ValueError("expected a sample of four aggregate demands")
    if any(type(n) is not int or not 0 <= n <= BUDGET for n in sample.demand):
        raise ValueError("expected CPU demand in 0..100")
    if type(sample.used_pct) is not int or not 0 <= sample.used_pct <= 100:
        raise ValueError("expected memory usage in 0..100")
    if type(sample.user_hidden) is not bool or type(sample.unload_grant) is not bool:
        raise ValueError("expected boolean flags")
    if type(sample.ai_state) is not str or sample.ai_state not in ("idle", "active", "absent"):
        raise ValueError("unknown AI state")

    level = _pressure(previous, sample.used_pct)
    unload = level != "low" and sample.ai_state == "idle" and sample.unload_grant
    return Decision(level, _allocate(level, sample.demand), unload)


def demo():
    """Synthetic replay. Print recommendations, never execute them."""
    busy = Work(100, 100, 100, 100)
    trace = (
        Sample(60, busy, False, "idle", True),
        Sample(75, busy, True, "idle", False),
        Sample(72, busy, True, "active", True),
        Sample(90, busy, True, "active", True),
        Sample(82, busy, True, "idle", True),
        Sample(80, busy, True),
        Sample(66, busy, False),
        Sample(65, busy, False),
    )
    level = "low"
    transitions = unloads = 0
    totals = [0] * len(busy)
    print("HOST synthetic decisions; CPU order: foreground, user, background, VM")
    for step, sample in enumerate(trace, 1):
        next_level, cpu, unload = decide(level, sample)
        transitions += next_level != level
        level = next_level
        unloads += unload
        totals = [a + b for a, b in zip(totals, cpu)]
        print(f"{step}: used={sample.used_pct}% {level} cpu={tuple(cpu)} "
              f"hidden={sample.user_hidden} ai={sample.ai_state} "
              f"grant={sample.unload_grant} propose_unload={unload}")
    print(f"ticks={len(trace)} transitions={transitions} "
          f"unload_proposals={unloads} cpu_totals={tuple(totals)}")


if __name__ == "__main__":
    demo()
