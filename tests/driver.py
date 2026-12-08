#!/usr/bin/env python3
"""
Subprocess entry point for the CLI tests.

Runs gmail_insert.main() with insert_message() replaced by a scripted fake,
so exit codes, spool contents and per-user credential use can be observed
exactly as procmail and cron would see them.  Never touches the network.

Environment:
    GMAIL_TEST_MODE   ok            every insert succeeds
                      always_fail   every insert raises HTTP 500 (issue #1)
                      flaky:N       the first N attempts fail, then success
                      http:CODE     every insert raises that HTTP status
    GMAIL_TEST_AUDIT  optional path; one JSON line per successful insert,
                      recording the token file the service was built from,
                      the subject, the attempt number, and the SHA-256
                      and length of the exact bytes the API would receive
"""

import base64
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "stubs"))
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))

# These must follow the sys.path setup above, which puts the stubs first.
# pylint: disable=wrong-import-position,wrong-import-order
import gmail_insert as g                                    # noqa: E402
from googleapiclient.errors import HttpError                # noqa: E402
# pylint: enable=wrong-import-position,wrong-import-order

MODE = os.environ.get("GMAIL_TEST_MODE", "ok")
AUDIT = os.environ.get("GMAIL_TEST_AUDIT") or None
BACKEND_ERROR = "Temporary System Problem."                 # verbatim from issue #1

_attempts = {"n": 0}


class _CaptureService:
    """Just enough of the Gmail client to capture what import_() is sent."""

    def __init__(self):
        self.body = None

    def users(self):
        """Chainable, like the real resource."""
        return self

    def messages(self):
        """Chainable, like the real resource."""
        return self

    def import_(self, userId=None, body=None, **kwargs):  # pylint: disable=invalid-name,unused-argument
        """Capture the request body; the signature mirrors the real API."""
        self.body = body
        return self

    def execute(self):
        """Nothing to execute: the body has been captured."""
        return {}


_real_insert = g.insert_message


def api_payload(raw: bytes) -> bytes:
    """Run the real insert_message() and decode what it would upload."""
    capture = _CaptureService()
    _real_insert(capture, raw)
    return base64.urlsafe_b64decode(capture.body["raw"])


def _record(service, raw, attempt, payload):
    if not AUDIT:
        return
    entry = {
        "token": os.path.basename(getattr(service, "token_file", None) or "?"),
        "subject": g.describe(raw)["subject"],
        "attempt": attempt,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "length": len(payload),
    }
    with open(AUDIT, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def fake_insert(service, raw: bytes) -> dict:
    """Stand-in for gmail_insert.insert_message(), scripted by GMAIL_TEST_MODE."""
    _attempts["n"] += 1
    attempt = _attempts["n"]

    if MODE == "always_fail":
        raise HttpError(500, BACKEND_ERROR)
    if MODE.startswith("http:"):
        raise HttpError(int(MODE.split(":", 1)[1]), "Scripted failure")
    if MODE.startswith("flaky:") and attempt <= int(MODE.split(":", 1)[1]):
        raise HttpError(500, BACKEND_ERROR)

    # Invariant worth asserting on every delivery: the mbox envelope line
    # must never reach the API, and the payload must be valid base64url.
    payload = api_payload(raw)
    assert not payload.startswith(b"From "), "mbox envelope leaked into API payload"

    _record(service, raw, attempt, payload)
    return {
        "id": f"TESTID{attempt}",
        "threadId": f"TESTTHREAD{attempt}",
        "labelIds": ["INBOX", "UNREAD"],
    }


g.insert_message = fake_insert

if __name__ == "__main__":
    sys.exit(g.main())
