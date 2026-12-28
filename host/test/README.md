# QA-01 | HOST-only serial verdict and process capture

Run the synthetic fixtures with the existing Windows Python; no installation required.

```powershell
& 'C:\Users\Никита\AppData\Local\Python\pythoncore-3.14-64\python.exe' -B -m unittest discover -s 'C:\dev\ghostos-wt\QA-01\host\test' -v
```

`serial_verdict.matches_boot` checks one completed COM1 byte capture against trusted host inputs from the ARCH-01 proposal. It expects lowercase hex commit/build IDs (40/64 digits), process exit 33, elapsed monotonic time in [0, 60 s), and explicit false timeout and truncation flags. The caller must enforce the deadline and 1 MiB cap while capturing through exit.

One exact ASCII success line is required (LF or CRLF). The checker rejects an incomplete final line and reserves BOOT_OK, BOOT_FAIL and PANIC case-insensitively across the entire capture, even inside diagnostics. Only the exact uppercase success line counts.

A true verdict is not a boot result. These tests use synthetic bytes in memory. No QEMU launch, provenance check, guest panic injection, cold-boot series or M0 acceptance is implemented here.

## Process experiment

`fixture_capture.capture_fixture` runs only the named, fixed scenarios in `synthetic_producer.py` via the same isolated Python interpreter. It accepts neither an executable nor a command line. The child has no descendants or stdin. Two readers drain stdout (synthetic serial, 1 MiB) and stderr (diagnostics, 64 KiB) separately in memory. An extra byte is detected but not retained. Diagnostics cannot supply success; PANIC or BOOT_FAIL on either stream rejects it.

The monotonic budget starts before spawning and includes exit, even after EOF. The OS spawn call itself cannot be preempted; an overrun still fails. On timeout or overflow the monitor kills only its own live producer, waits for exit, drains or closes pipes and joins both readers. Cleanup can outlast the deadline. The tests shorten the deadline for stalls; fixture stalls also have an independent eight-second safety stop (failure exit 124). No logs are written. This experiment does not supervise arbitrary processes or process trees.
