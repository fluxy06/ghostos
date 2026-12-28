"""HOST reference for the proposed M0 build identity, not an approval gate."""

from dataclasses import dataclass
from hashlib import sha256
import re
from typing import BinaryIO


# Single inputs or reviewed, deterministic bundle manifests. Never an ELF or ISO.
INPUTS = frozenset({
    "boot_config", "build_flags", "cargo", "cargo_lock", "iso_builder",
    "iso_flags", "limine_efi", "limine_protocol", "linker", "linker_script",
    "rustc", "target_core", "test_mode",
})


def stream_digest(stream: BinaryIO) -> str:
    """Hash a nonempty binary stream from its current position to EOF."""
    state = sha256()
    size = 0
    while True:
        chunk = stream.read(65536)
        if not isinstance(chunk, bytes):
            raise ValueError("input must be a blocking binary stream")
        if not chunk:
            break
        state.update(chunk)
        size += len(chunk)
    if not size:
        raise ValueError("empty input")
    return state.hexdigest()


@dataclass(frozen=True)
class Identity:
    commit: str
    manifest: bytes

    @property
    def build_id(self) -> str:
        return sha256(self.manifest).hexdigest()


def identify(commit: str, inputs: dict[str, str]) -> Identity:
    """Combine the independent Git ID and measured input digests, not guest data."""
    if (type(commit) is not str or not re.fullmatch("[0-9a-f]{40}", commit)
            or commit == "0" * 40):
        raise ValueError("expected a full, non-null Git commit")
    if type(inputs) is not dict or set(inputs) != INPUTS:
        raise ValueError("unexpected or missing build fields")
    fields = inputs.copy()
    for name, value in fields.items():
        if (type(value) is not str or not re.fullmatch("[0-9a-f]{64}", value)
                or value == "0" * 64 or value == sha256(b"").hexdigest()):
            raise ValueError(f"invalid digest for {name}")
    fields["source_commit"] = sha256(commit.encode("ascii")).hexdigest()
    manifest = "".join(f"{key}={fields[key]}\n" for key in sorted(fields))
    return Identity(commit, manifest.encode("ascii"))


def verify_media(stream: BinaryIO, expected: str) -> None:
    """Verify the entire seekable image; leave it at offset 0 on success."""
    if type(expected) is not str or not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("invalid expected media digest")
    if not stream.seekable() or stream.seek(0) != 0:
        raise ValueError("cannot establish start of media")
    if stream_digest(stream) != expected:
        raise ValueError("media mismatch")
    if stream.seek(0) != 0:
        raise ValueError("cannot rewind verified media")
