"""AI-02 HOST model. Only trusted fixtures hold the reviewer and endpoint objects."""

from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic_ns
from typing import NamedTuple


class Denied(Exception):
    """The message is a fixed outcome code, never caller input."""


class Proposal(NamedTuple):
    actor: str
    document: str
    version: int
    operation: str
    text: str


@dataclass(slots=True)
class _Session:
    actor: str
    document: str
    handle: object = field(default_factory=object)
    proposal: Proposal | None = None
    grant: object | None = None
    expires: int = 0


class Policy:
    MAX_BYTES = 4096
    MAX_SESSIONS = 32
    TTL_NS = 30_000_000_000

    def __init__(self, reviewer, clock=monotonic_ns):
        if type(reviewer) is not object:
            raise TypeError("expected an opaque reviewer")
        self._reviewer = reviewer
        self._clock = clock
        self._lock = Lock()
        self._documents = {"notes": (0, ""), "scratch": (0, "")}
        self._sessions = {}
        self._audit = deque(maxlen=256)

    @property
    def audit(self):
        with self._lock:
            return tuple(self._audit)

    def _require(self, condition, reason):
        if not condition:
            self._audit.append(reason)
            raise Denied(reason)

    def _session(self, endpoint):
        self._require(type(endpoint) is object and endpoint in self._sessions, "bad_session")
        return self._sessions[endpoint]

    def open(self, reviewer, actor, document):
        """Trusted fixture injects one identity and one object per endpoint."""
        with self._lock:
            self._require(reviewer is self._reviewer, "not_reviewer")
            self._require(type(actor) is str and 0 < len(actor) <= 64, "bad_actor")
            self._require(type(document) is str and document in self._documents, "bad_object")
            self._require(len(self._sessions) < self.MAX_SESSIONS, "session_limit")
            endpoint = object()
            session = self._sessions[endpoint] = _Session(actor, document)
            return endpoint, session.handle

    def snapshot(self, reviewer, document):
        with self._lock:
            self._require(reviewer is self._reviewer, "not_reviewer")
            self._require(type(document) is str and document in self._documents, "bad_object")
            return self._documents[document]

    def propose(self, endpoint, handle, operation, text):
        with self._lock:
            session = self._session(endpoint)
            self._require(handle is session.handle, "bad_scope")
            self._require(type(operation) is str and operation == "replace", "bad_operation")
            self._require(type(text) is str and len(text) <= self.MAX_BYTES, "bad_payload")
            try:
                size = len(text.encode("utf-8"))
            except UnicodeEncodeError:
                size = self.MAX_BYTES + 1
            self._require(size <= self.MAX_BYTES, "bad_payload")
            version, _ = self._documents[session.document]
            # One slot per session; replacement never inherits a previous review.
            session.grant = None
            session.proposal = Proposal(session.actor, session.document, version, operation, text)
            self._audit.append("proposed")
            return session.proposal

    def review(self, reviewer, endpoint, proposal, *, approve):
        with self._lock:
            self._require(reviewer is self._reviewer, "not_reviewer")
            session = self._session(endpoint)
            self._require(proposal is not None and proposal is session.proposal, "bad_proposal")
            self._require(session.grant is None, "already_reviewed")
            if approve is not True:
                session.proposal = None
                self._audit.append("rejected")
                return None
            session.expires = self._clock() + self.TTL_NS
            session.grant = object()
            self._audit.append("approved")
            return session.grant

    def execute(self, endpoint, grant):
        """Consume once, even on failed preconditions. No replacement arguments."""
        with self._lock:
            session = self._session(endpoint)
            self._require(grant is not None and grant is session.grant, "bad_grant")
            change = session.proposal
            session.grant = session.proposal = None
            self._require(self._clock() < session.expires, "expired")
            version, _ = self._documents[session.document]
            self._require(change.version == version, "version_changed")
            self._documents[session.document] = (version + 1, change.text)
            self._audit.append("applied")
            return version + 1

    def revoke(self, reviewer, endpoint):
        with self._lock:
            self._require(reviewer is self._reviewer, "not_reviewer")
            self._session(endpoint)
            del self._sessions[endpoint]
            self._audit.append("revoked")
