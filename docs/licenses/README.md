# LIC-01 | Offline inventory review

`THIRD_PARTY.yml` uses the JSON subset of YAML. Nothing is approved. ADR-001–004 set architectural direction, not permission to import binaries, code or models. Windows AMD64 Python 3.14.7 was observed for local checks only; that is neither the selected build environment nor a redistribution decision.

## Check

Use an existing Python 3.12+ with the standard library. In PowerShell, set `$py` to the interpreter path and `$root` to the absolute LIC-01 checkout path:

```powershell
& $py -B -m unittest discover -s "$root\tools" -p "test_*.py" -v
& $py -B "$root\tools\check_inventory.py" --lint
& $py -B "$root\tools\check_inventory.py" --gate m0
```

The default gate is `m0`. Use `--gate ai-llama` or `--gate ai-candle` for alternative HOST CPU experiments, each with a separate tokenizer and weight record. Never include these in boot media. Exit 2 means invalid inventory or arguments; 1 means blocked; 0 means the selected metadata check passed. **Lint alone does not check readiness.** The checker neither reads artifact bytes nor grants permission to fetch, build, boot or publish.

## Record and review

1. A new component needs a reviewed change to the checker scope and inventory together. Mark it `pending` when its upstream is identified or `blocked` when unresolved or rejected. Use `null` for missing evidence. Both states stop the affected gate. The initial candidate links are research leads, not verified release URLs.
2. Before import, specify an immutable version or commit, exact artifact URL, trusted SHA-256, platform, optional features, distribution scope and transitive review. Split bundles into additional records where independent inputs need their own pins. Match Limine protocol and EFI artifacts, and the OVMF code and variable template. Keep VM firmware distinct from the ISO. Check compiler-linked runtime objects separately from build tools.
3. Review the exact LICENSE, SPDX expression, transitive notices and any applicable distribution conditions. Record the evidence path, enabled features and dependency closure; require the model card and separate weight/tokenizer rights for AI. Unknown or conflicting terms remain blocked for owner review.
4. Only Nikita can approve. Record the decision reference and, in a separately reviewed change, bind `APPROVED_RECORDS[name]` to the full `fingerprint(name, row)` of the approved record. A status edit alone is insufficient. A changed record requires a new decision. This local review list is not a signature or protection against edits to the checker itself.
5. Before any build, independently verify actual files against approved hashes, capture the dependency lock and review the delivered file list. Private CI, protected review, secret scanning, artifact verification and SBOM generation are not implemented here.

## Notice register

No third-party payload has been imported in LIC-01. No notice has been cleared. For each approved item, `notices` must reference the reviewed attribution, LICENSE/NOTICE texts, required source or offer and placement, or an explicit reviewed reason for no shipped notice. Use a separate bundle for VM tools if distributed. Never infer model rights from engine rights.
