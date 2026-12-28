# RES-01 | HOST resource-policy experiment

Question: can a small deterministic rule protect interactive work, keep a
hidden user job progressing and avoid repeated pressure transitions? This is
a synthetic trace for proposed ADR-012. No system settings, scheduler, VM,
model, file data or real memory counters participate.

## Reproduce in PowerShell

```powershell
$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
$dir = 'C:\dev\ghostos-wt\RES-01\host\resource'
& $py -B "$dir\governor.py"
& $py -B -m unittest discover -s "$dir" -p 'test_*.py' -v
```

## Assumptions under test

Each call receives the previous pressure level and an immutable sample.
The memory percentage represents synthetic pressure, not computer telemetry.
One tick provides 100 abstract CPU units. Each aggregate class requests
0 to 100. Repeated rounds distribute at most the weight per class in the
order shown; unused units return to the next round until no demand remains
within quota. Every requesting class gets at least one unit per tick.
Visibility is reported but does not change the class of a user job.

| Level | Entry on rise | Release on fall | Foreground / user / background / VM weights | VM CPU ceiling per tick |
|---|---|---|---|---|
| Low | initial | n/a | 5 / 3 / 2 / 1 | 15 |
| High | at least 75% | at most 65% | 6 / 3 / 1 / 1 | 10 |
| Critical | at least 90% | at most 80% | 7 / 3 / 1 / 1 | 5 |

A large change may skip the middle level. Only high or critical pressure
with an idle AI and an explicit current grant proposes an unload. The flag
is a trusted synthetic input, not authorization logic. An executor would
need to recheck authority and idleness. No action actually runs.

## Evidence and limits

The eight busy ticks replay 60, 75, 72, 90, 82, 80, 66, 65%. Expected:
four transitions, one unload proposal on tick 5, aggregate allocations
438 / 210 / 88 / 64 out of 800 units. Tests also cover all 768 combinations
of four sample demands per class at three pressure levels. The class-level
progress guarantee says nothing about individual tasks within a class.
The VM ceiling is CPU-only; memory admission, I/O, actual latency, energy
and native enforcement need separate experiments. No comparison with
another OS follows from these counters.
