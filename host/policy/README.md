# AI-02 | HOST policy model

Synthetic control-flow test, not a sandbox, model runtime, kernel or IPC implementation.
Run with the installed Python standard library (PowerShell):

```powershell
& "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe" -B -m unittest discover -s 'C:\dev\ghostos-wt\AI-02\host\policy' -p test_policy.py -v
```

The trusted fixture owns the reviewer, injects a monotonic clock and opens an
endpoint for an actor and one in-memory document. The only simulated model
input is a proposed operation and text. Only `replace` is supported; paths,
identity claims, network and shell actions confer no rights. Text is inert.
The host supplies the endpoint and matching handle, never the prompt.

The reviewer checks the immutable proposal against the document snapshot.
Only explicit approval of that exact proposal yields an opaque, 30-second
grant for the trusted executor. A new valid proposal invalidates the old one.
Execution takes no editable arguments. Under one lock it consumes the grant,
checks expiry and object version, then replaces the synthetic text. A stale
version requires a new proposal and review. Revocation closes the endpoint;
it cannot undo completed writes or recall data already read.

Limits: two documents, 32 sessions, one outstanding proposal per session,
4096 UTF-8 bytes per replacement, last 256 audit outcome codes only.
Python object identity stands in for trusted handles; this does not protect
against code in the interpreter. The lock covers only this in-memory store.
Real storage would need atomic version checking at the point of mutation to
avoid time-of-check/time-of-use races. No real files, network or guest tests.
