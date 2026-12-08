"""
Regression tests for message content that has broken gmail_insert before.

Three families of real-world mail caused trouble in the past:

  1. Microsoft-style headers in non-standard formats (brackets inside
     angle-addr and msg-id, empty X-MS-* values, odd Date forms, ...).
  2. UTF-8 in places the message does not declare it - parts labelled
     us-ascii or iso-8859-1, raw UTF-8 in header fields - plus bytes that
     are not valid UTF-8 at all.
  3. Several messages in one mbox, including spam reports that wrap the
     original as message/rfc822.

The fixtures in sample_messages.py reproduce those *shapes* with invented
content.  The invariants checked here are the ones that matter for a
procmail delivery agent:

  * header parsing for logs / JSON / spool metadata never raises and never
    falls back to "(unparsed)";
  * the bytes Gmail receives are exactly the input minus the mbox envelope
    line - no re-encoding, no charset "fixing", no lost bytes;
  * the spool stores the original bytes and --flush delivers them intact;
  * an mbox is split into exactly its messages, no more and no fewer.
"""

import hashlib
import json
from pathlib import Path

# support must be imported first: it puts the stubs on sys.path.
# pylint: disable=wrong-import-order
import support
import gmail_insert as g
import sample_messages as samples

FAST = ["--initial-backoff", "0.01", "--max-backoff", "0.02"]

# Anything in stderr matching these means an exception escaped somewhere,
# even if the exit code still looks fine (logging swallows its own errors).
CRASH_MARKERS = (b"Traceback", b"--- Logging error ---")


def base_args(spool, tokens, *extra):
    """Common CLI arguments: private spool and tokens, fast retries."""
    return ["--spool-dir", str(spool), "--token-dir", str(tokens), *FAST, *extra]


def sha256(data: bytes) -> str:
    """Hex digest, as the driver's audit log records it."""
    return hashlib.sha256(data).hexdigest()


def without_envelope(raw: bytes) -> bytes:
    """Reference implementation: drop the first line iff it is 'From '."""
    if raw.startswith(b"From "):
        return raw.split(b"\n", 1)[1]
    return raw


def expect_clean_stderr(done, label):
    """Fail if an exception escaped anywhere, even with a good exit code."""
    for marker in CRASH_MARKERS:
        support.expect(marker not in done.stderr,
                       f"{label}: {marker.decode()} in stderr:\n"
                       f"{done.stderr.decode(errors='replace')}")


def each_sample():
    """(name, raw bytes) for every single-message fixture."""
    for name, build in samples.SINGLE_MESSAGES.items():
        yield name, build()


# ---------------------------------------------------------------------------
# Header parsing (used for logging, --json output and spool metadata)
# ---------------------------------------------------------------------------

def test_describe_never_falls_back_to_unparsed():
    for name, raw in each_sample():
        info = g.describe(raw)
        for key in ("from", "subject", "date", "message-id"):
            support.expect(isinstance(info[key], str),
                           f"{name}: {key} is {type(info[key]).__name__}")
        support.expect(info["subject"] != "(unparsed)",
                       f"{name}: header parsing failed outright: {info}")
        support.expect(info["subject"] != "(no subject)",
                       f"{name}: Subject was lost: {info}")


def test_describe_output_is_json_serialisable():
    """It ends up in --json output and the spool sidecar."""
    for name, raw in each_sample():
        info = g.describe(raw)
        try:
            round_trip = json.loads(json.dumps(info))
        except (TypeError, ValueError) as exc:
            raise AssertionError(f"{name}: describe() not JSON-safe: {exc}") from exc
        support.expect(round_trip == info, f"{name}: JSON round trip changed it")


def test_bracketed_microsoft_addresses_keep_their_identity():
    """`Name <[addr]>` and `<[id@host]>` are invalid but must not crash."""
    info = g.describe(samples.bracketed_ms_headers())
    support.expect(samples.BRACKET_DISPLAY_NAME in info["from"],
                   f"display name lost from {info['from']!r}")
    support.expect(info["subject"] == samples.BRACKET_SUBJECT,
                   f"subject was {info['subject']!r}")
    support.expect(info["message-id"] == samples.BRACKET_MESSAGE_ID,
                   f"Message-ID mangled: {info['message-id']!r}")


def test_exchange_header_oddities_parse():
    info = g.describe(samples.exchange_headers())
    support.expect(info["subject"] == samples.EXCHANGE_SUBJECT,
                   f"subject was {info['subject']!r}")
    support.expect("Planning Team – Example" in info["from"],
                   f"encoded-word display name not decoded: {info['from']!r}")
    support.expect(info["date"], "a two-digit-year Date should still be reported")
    support.expect(info["message-id"] == "", "there is no Message-ID to report")


def test_every_header_of_every_sample_can_be_read():
    """
    Not just the four describe() uses: a future log line or metadata field
    must not be the thing that finally trips over an X-MS-* header.
    """
    for name, raw in each_sample():
        msg = g.parse_headers(raw)
        for key in msg.keys():
            try:
                value = g.header_text(msg, key)
            except Exception as exc:                        # noqa: BLE001
                raise AssertionError(f"{name}: header {key!r} raised "
                                     f"{type(exc).__name__}: {exc}") from exc
            support.expect(isinstance(value, str),
                           f"{name}: header {key!r} gave {type(value).__name__}")


def test_header_text_falls_back_when_the_stdlib_parser_breaks():
    """
    Python 3.11's msg-id parser raises IndexError on <[id@host]>; newer
    versions cope.  Force a parser failure on every version so the
    fallback path is exercised everywhere, not only on 3.11.
    """
    msg = g.parse_headers(samples.exchange_headers())

    class Broken(type(msg)):  # pylint: disable=too-few-public-methods
        """A message whose structured header parsing always fails."""

        def get(self, *args, **kwargs):
            """What Python 3.11 does with <[id@host]>."""
            raise IndexError("list index out of range")

    msg.__class__ = Broken
    support.expect(g.header_text(msg, "Subject") == samples.EXCHANGE_SUBJECT,
                   "raw fallback did not return the subject")
    support.expect("Planning Team \u2013 Example" in g.header_text(msg, "From"),
                   "raw fallback did not decode the encoded-word")
    support.expect(g.header_text(msg, "Message-ID", "none") == "none",
                   "absent header should give the default")
    support.expect("\n" not in g.header_text(msg, "X-Microsoft-Antispam-Message-Info"),
                   "folded header was not unfolded")


def test_encoded_word_subject_with_emoji_decodes():
    info = g.describe(samples.utf8_in_ascii_part())
    support.expect(info["subject"] == samples.UNDECLARED_UTF8_SUBJECT,
                   f"subject was {info['subject']!r}")


def test_raw_utf8_in_headers_decodes():
    info = g.describe(samples.utf8_headers_and_odd_boundary())
    support.expect(info["subject"] == samples.RAW_UTF8_SUBJECT,
                   f"subject was {info['subject']!r}")
    support.expect(samples.RAW_UTF8_FROM_NAME in info["from"],
                   f"from was {info['from']!r}")


def test_invalid_utf8_in_headers_is_tolerated():
    info = g.describe(samples.invalid_utf8_header())
    support.expect(info["subject"].startswith("Caf"),
                   f"subject was {info['subject']!r}")
    support.expect("legacy@example.org" in info["from"],
                   f"from was {info['from']!r}")


def test_every_mime_part_can_be_decoded():
    """
    Parts that lie about their charset must still decode under the parser
    policy gmail_insert uses, so nothing that walks the message can crash.
    """
    for name, raw in each_sample():
        msg = g.parse_headers(raw)
        for part in msg.walk():
            if part.is_multipart() or part.get_content_type() == "message/rfc822":
                continue
            try:
                part.get_content()
            except Exception as exc:                        # noqa: BLE001
                raise AssertionError(
                    f"{name}: {part.get_content_type()} part raised "
                    f"{type(exc).__name__}: {exc}") from exc


def test_mislabelled_utf8_bodies_are_visible_to_the_parser():
    """Guard against the fixtures being 'fixed' into plain ASCII."""
    support.expect("•".encode() in samples.utf8_in_ascii_part(),
                   "us-ascii fixture lost its undeclared UTF-8")
    support.expect(samples.LATIN1_DECLARED_PREVIEW.encode()
                   in samples.utf8_in_latin1_part(),
                   "iso-8859-1 fixture lost its undeclared UTF-8")
    for name, raw in each_sample():
        support.expect(not raw.isascii() or name in ("bracketed_ms_headers",
                                                     "exchange_headers"),
                       f"{name}: fixture unexpectedly pure ASCII")


# ---------------------------------------------------------------------------
# Payload integrity - what Gmail receives
# ---------------------------------------------------------------------------

def test_strip_envelope_removes_only_the_envelope_line():
    for name, raw in each_sample():
        stripped = g.strip_envelope(raw)
        support.expect(stripped == without_envelope(raw),
                       f"{name}: strip_envelope changed more than line 1")
        support.expect(not stripped.startswith(b"From "),
                       f"{name}: envelope survived")


def test_cli_delivers_each_sample_byte_for_byte():
    for name, raw in each_sample():
        spool, tokens = support.temp_spool(), support.token_dir(0)
        audit = support.audit_file()
        done = support.run_cli(base_args(spool, tokens, "--json", "--debug"),
                               stdin=raw, audit=audit)
        support.expect(done.returncode == 0,
                       f"{name}: exit {done.returncode}: {done.stderr[-2000:]}")
        expect_clean_stderr(done, name)

        results = support.json_output(done)
        support.expect([r["status"] for r in results] == ["ok"],
                       f"{name}: unexpected results {results}")

        rows = support.read_audit(audit)
        support.expect(len(rows) == 1, f"{name}: {len(rows)} deliveries")
        expected = without_envelope(raw)
        support.expect(rows[0]["sha256"] == sha256(expected),
                       f"{name}: Gmail would receive different bytes "
                       f"({rows[0]['length']} vs {len(expected)})")
        support.expect(not support.spool_files(spool), f"{name}: spooled")


def test_cli_survives_an_ascii_only_locale():
    """
    procmail often runs with a bare environment (LANG unset / C locale).
    Logging and JSON output of non-ASCII subjects must not crash there.
    """
    for name, raw in each_sample():
        spool, tokens = support.temp_spool(), support.token_dir(0)
        audit = support.audit_file()
        done = support.run_cli(
            base_args(spool, tokens, "--json", "--debug"),
            stdin=raw, audit=audit,
            env={"LC_ALL": "C", "LANG": "C", "PYTHONIOENCODING": "ascii",
                 "PYTHONUTF8": "0"})
        support.expect(done.returncode == 0,
                       f"{name}: exit {done.returncode}: {done.stderr[-2000:]}")
        expect_clean_stderr(done, name)
        support.expect(support.json_output(done)[0]["status"] == "ok",
                       f"{name}: not delivered")
        support.expect(support.read_audit(audit)[0]["sha256"]
                       == sha256(without_envelope(raw)),
                       f"{name}: payload altered under the C locale")


def test_spool_and_flush_preserve_each_sample_byte_for_byte():
    for name, raw in each_sample():
        spool, tokens = support.temp_spool(), support.token_dir(0)
        audit = support.audit_file()

        parked = support.run_cli(base_args(spool, tokens, "--json"),
                                 mode="always_fail", stdin=raw)
        support.expect(parked.returncode == 0,
                       f"{name}: exit {parked.returncode}: {parked.stderr[-2000:]}")
        expect_clean_stderr(parked, name)
        files = support.spool_files(spool)
        support.expect(len(files) == 1, f"{name}: expected 1 spool file, {files}")
        support.expect(files[0].read_bytes() == raw,
                       f"{name}: spool file differs from stdin")

        sidecar = files[0].with_suffix(".json")
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AssertionError(f"{name}: unreadable sidecar: {exc}") from exc
        support.expect(meta["user"] == 0, f"{name}: sidecar lost the user")

        flushed = support.run_cli(base_args(spool, tokens, "--flush"),
                                  audit=audit)
        support.expect(flushed.returncode == 0,
                       f"{name}: flush exit {flushed.returncode}: "
                       f"{flushed.stderr[-2000:]}")
        expect_clean_stderr(flushed, name)
        rows = support.read_audit(audit)
        support.expect(len(rows) == 1 and
                       rows[0]["sha256"] == sha256(without_envelope(raw)),
                       f"{name}: flushed payload differs from the original")
        support.expect(not support.spool_files(spool), f"{name}: spool not drained")


# ---------------------------------------------------------------------------
# Several messages in one mbox
# ---------------------------------------------------------------------------

def test_split_mbox_finds_every_message():
    parts = samples.multi_message_parts()
    chunks = g.split_mbox(samples.multi_message_mbox())
    support.expect(len(chunks) == len(parts),
                   f"expected {len(parts)} messages, split into {len(chunks)}")
    for chunk in chunks:
        support.expect(chunk.startswith(b"From "),
                       f"chunk does not start at an envelope: {chunk[:40]!r}")
    # Order is not asserted: Gmail sorts by date, so delivery order is moot.
    support.expect(sorted(chunks) == sorted(parts),
                   "split chunks are not exactly the original messages")


def test_split_mbox_does_not_split_on_quoted_or_midline_from():
    chunks = g.split_mbox(samples.multi_message_mbox())
    tricky = [c for c in chunks
              if g.describe(c)["subject"] == samples.MBOX_SUBJECTS[3]]
    support.expect(len(tricky) == 1, "tricky-body message missing or duplicated")
    for line in samples.TRICKY_BODY_LINES:
        support.expect(line.encode() in tricky[0],
                       f"body line lost or altered: {line!r}")


def test_split_mbox_keeps_wrapped_originals_inside_their_report():
    """message/rfc822 attachments are part of the report, not new messages."""
    chunks = g.split_mbox(samples.multi_message_mbox())
    subjects = sorted(g.describe(c)["subject"] for c in chunks)
    support.expect(subjects == sorted(samples.MBOX_SUBJECTS),
                   f"wrong subjects after split: {subjects}")
    for chunk in chunks:
        if b"message/rfc822" in chunk:
            support.expect(b"original message before SpamAssassin" in chunk
                           and b"Do not reply to this message." in chunk,
                           "the wrapped original was cut off its report")


def test_split_mbox_leaves_single_messages_whole():
    for name, raw in each_sample():
        chunks = g.split_mbox(raw)
        support.expect(len(chunks) == 1, f"{name}: split into {len(chunks)}")
        support.expect(chunks[0] == raw,
                       f"{name}: single message altered by split_mbox")


def test_split_mbox_keeps_the_final_byte_without_a_trailing_newline():
    """
    The last message used to lose its final byte.  With a trailing newline
    that was invisible; without one it ate real content - here the closing
    MIME boundary's "--", which would leave the message malformed.
    """
    parts = samples.multi_message_parts()
    raw = samples.multi_message_mbox() + b"\n" + samples.utf8_in_ascii_part()
    raw = raw.rstrip(b"\n")
    support.expect(raw.endswith(b"_MIXED==--"), "fixture should end mid-line")
    chunks = g.split_mbox(raw)
    support.expect(len(chunks) == len(parts) + 1,
                   f"expected {len(parts) + 1} messages, got {len(chunks)}")
    last = [c for c in chunks if c.startswith(b"From news@shop.example.com")]
    support.expect(len(last) == 1, "final message missing")
    support.expect(last[0].endswith(b"_MIXED==--"),
                   f"final bytes lost: ...{last[0][-20:]!r}")


def test_split_mbox_keeps_a_lone_message_without_a_trailing_newline():
    raw = samples.utf8_in_latin1_part().rstrip(b"\n")
    support.expect(g.split_mbox(raw) == [raw], "lone message was truncated")


def test_split_mbox_accepts_a_bare_message():
    raw = without_envelope(samples.utf8_in_ascii_part())
    support.expect(g.split_mbox(raw) == [raw], "bare message was altered")


def test_cli_mbox_delivers_every_message_intact():
    parts = samples.multi_message_parts()
    spool, tokens = support.temp_spool(), support.token_dir(0)
    audit = support.audit_file()
    done = support.run_cli(base_args(spool, tokens, "--mbox", "--json", "--debug"),
                           stdin=samples.multi_message_mbox(), audit=audit)
    support.expect(done.returncode == 0,
                   f"exit {done.returncode}: {done.stderr[-2000:]}")
    expect_clean_stderr(done, "mbox")

    results = support.json_output(done)
    support.expect([r["status"] for r in results] == ["ok"] * len(parts),
                   f"unexpected results {results}")

    rows = support.read_audit(audit)
    support.expect(sorted(r["subject"] for r in rows)
                   == sorted(samples.MBOX_SUBJECTS),
                   f"delivered subjects {[r['subject'] for r in rows]}")

    expected = {sha256(without_envelope(p)) for p in parts}
    for row in rows:
        support.expect(row["sha256"] in expected,
                       f"{row['subject']!r}: payload is not the original message")


def test_cli_mbox_spools_each_message_separately_and_flushes_them_all():
    parts = samples.multi_message_parts()
    spool, tokens = support.temp_spool(), support.token_dir(0)
    audit = support.audit_file()

    parked = support.run_cli(base_args(spool, tokens, "--mbox", "--json"),
                             mode="always_fail",
                             stdin=samples.multi_message_mbox())
    support.expect(parked.returncode == 0,
                   f"exit {parked.returncode}: {parked.stderr[-2000:]}")
    files = support.spool_files(spool)
    support.expect(len(files) == len(parts),
                   f"expected {len(parts)} spool files, got {len(files)}")
    support.expect(sorted(f.read_bytes() for f in files) == sorted(parts),
                   "spool files are not exactly the original messages")

    flushed = support.run_cli(base_args(spool, tokens, "--flush"), audit=audit)
    support.expect(flushed.returncode == 0,
                   f"flush exit {flushed.returncode}: {flushed.stderr[-2000:]}")
    expect_clean_stderr(flushed, "mbox flush")
    support.expect(sorted(r["subject"] for r in support.read_audit(audit))
                   == sorted(samples.MBOX_SUBJECTS),
                   "not every spooled message was flushed")
    support.expect(not support.spool_files(spool), "spool not drained")
    support.expect(not list(Path(spool).glob("*.json")), "sidecars left behind")
