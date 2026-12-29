"""Offline LIC-01 metadata gate. Never downloads, installs or runs artifacts."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


INVENTORY = Path(__file__).resolve().parents[1] / "THIRD_PARTY.yml"
M0 = {"git", "rust-toolchain", "rust-core", "limine", "limine-protocol",
      "xorriso", "qemu", "ovmf-code", "ovmf-vars", "python"}
AI = {"git", "rust-toolchain", "python", "model-weights", "tokenizer"}
GATES = {"m0": M0, "ai-llama": AI | {"llama.cpp"}, "ai-candle": AI | {"candle"}}
COMPONENTS = set.union(*GATES.values())
NON_HOST = {"limine": "guest-image", "limine-protocol": "guest-input",
            "rust-core": "guest-image", "ovmf-code": "vm-only", "ovmf-vars": "vm-only"}
EVIDENCE = {"pin", "artifact_url", "sha256", "spdx", "license_path", "notices",
            "features", "transitive_summary", "approval_ref"}
FIELDS = EVIDENCE | {"use", "distribution", "upstream", "status", "note"}

# Keyed by component. Only after owner review of the complete record and evidence.
APPROVED_RECORDS = {}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(name, record):
    canonical = json.dumps([name, record], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def validate(data):
    require(type(data) is dict and set(data) == {"schema", "decision_owner", "components"},
            "unexpected inventory structure")
    require(type(data["schema"]) is int and data["schema"] == 1
            and data["decision_owner"] == "Nikita", "unknown schema or owner")
    rows = data["components"]
    require(type(rows) is dict and set(rows) == COMPONENTS, "missing or unknown component")
    for name, row in rows.items():
        require(type(row) is dict and set(row) == FIELDS, f"{name}: invalid fields")
        status = row["status"]
        require(status in ("pending", "blocked", "verified", "approved"), f"{name}: unknown decision")
        nullable = EVIDENCE if status in ("pending", "blocked") else set()
        if status == "verified":
            nullable = {"approval_ref"}
            require(row["approval_ref"] is None, f"{name}: verified is not approved")
        if status == "blocked":
            nullable = nullable | {"upstream"}
        for field, value in row.items():
            if value is None and field in nullable:
                continue
            require(isinstance(value, str) and value.strip() and value.isprintable(),
                    f"{name}: invalid or missing {field}")
            if field in ("upstream", "artifact_url"):
                url = urlsplit(value)
                require(url.scheme == "https" and url.hostname and url.username is None
                        and not url.query and not url.fragment and " " not in value,
                        f"{name}: invalid {field}")
            if field == "sha256":
                require(re.fullmatch("[0-9a-f]{64}", value), f"{name}: invalid SHA-256")
        require(row["distribution"] == NON_HOST.get(name, "host-only"),
                f"{name}: scope changed")
        if status in ("verified", "approved"):
            require(not any(row[k].strip().lower() in {"unknown", "pending", "tbd", "noassertion"}
                            for k in EVIDENCE - nullable), f"{name}: unresolved evidence")
            require(row["pin"].strip().lower() not in {"main", "master", "trunk", "latest", "stable"},
                    f"{name}: floating pin")
        if status == "approved":
            require(APPROVED_RECORDS.get(name) == fingerprint(name, row),
                    f"{name}: no matching owner-reviewed record")
    return rows


def blockers(rows, gate):
    return sorted(name for name in GATES[gate] if rows[name]["status"] != "approved")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lint", action="store_true", help="validate inventory only")
    mode.add_argument("--gate", choices=GATES, default="m0")
    args = parser.parse_args()
    try:
        rows = validate(json.loads(INVENTORY.read_text(encoding="utf-8"),
                                   object_pairs_hook=unique_object))
    except (OSError, ValueError, RecursionError) as error:
        print(f"INVALID inventory: {error}", file=sys.stderr)
        return 2
    if args.lint:
        print(f"Valid inventory: {len(rows)} records. Readiness not checked.")
        return 0
    pending = blockers(rows, args.gate)
    if pending:
        print(f"BLOCKED {args.gate} ({len(pending)}): " + ", ".join(pending))
        return 1
    print(f"{args.gate}: inventory approved; artifact bytes not verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
