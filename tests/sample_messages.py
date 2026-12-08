"""
Synthetic messages that reproduce the shapes of mail that has broken
gmail_insert in the past.

Every address, name, domain, token and body here is invented (example.com,
example.net, example.org are reserved for exactly this).  What is copied
from the real-world failures is the *structure*: the header syntax, the
charset declarations, the MIME layout and the mbox framing - not the
content.

Three families of problem are covered:

  * Microsoft-style headers that do not follow RFC 5322: square brackets
    inside angle-addr and msg-id, encoded-words embedded mid-value in
    Authentication-Results, folded headers whose first line is empty,
    empty-valued X-MS-* headers, and unparseable Date values.
  * UTF-8 where the message says otherwise (or says nothing): 8-bit UTF-8
    in a part declared us-ascii / 7bit, UTF-8 inside a part declared
    iso-8859-1, raw UTF-8 in header fields, encoded-word subjects carrying
    4-byte characters (emoji), and bytes that are not valid UTF-8 at all.
  * Several messages in one mbox, including SpamAssassin-style reports
    that wrap the original as a message/rfc822 attachment, ">From "-quoted
    body lines, and bodies that mention "From " mid-line.

Every builder returns bytes exactly as they would arrive on stdin.
"""

import base64

ENVELOPE_DATE = "Wed Jun 10 09:14:52 2026"


def _b(text: str) -> bytes:
    """Encode a fixture, keeping any non-ASCII as raw UTF-8 bytes."""
    return text.replace("\r\n", "\n").encode("utf-8")


def _encoded_word(text: str) -> str:
    return "=?UTF-8?B?" + base64.b64encode(text.encode("utf-8")).decode() + "?="


# ---------------------------------------------------------------------------
# Microsoft-style, non-standard headers
# ---------------------------------------------------------------------------

BRACKET_SUBJECT = "Quarterly widget survey"
BRACKET_DISPLAY_NAME = "Widget Survey Desk"
BRACKET_MESSAGE_ID = ("<[0123456789abcdef0123456789abcdef-ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
                      "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567@outlook.example.com]>")


def bracketed_ms_headers() -> bytes:
    """
    From: and Message-ID: with the address wrapped in [...] inside <...>,
    as some Microsoft relays emit.  Neither is valid addr-spec / msg-id.
    """
    return _b(f"""\
From survey@mail.example.com  {ENVELOPE_DATE}
Return-Path: <survey@mail.example.com>
Authentication-Results: mx.example.net;
	dkim=pass (no signature error) header.i=@mail.example.com header.s=sel1 header.b=AbCdEf12;
	spf=pass (mx.example.net: domain of mail.example.com designates 192.0.2.10 as permitted sender) smtp.mailfrom=survey@mail.example.com smtp.helo=mail.example.com;
	dmarc=pass (Policy OK so accept message) header.from=mail.example.com
X-DMARC-Results: pass
Received: from mail.example.com (relay7.example.org [192.0.2.10])
	by mx.example.net
	for <recipient@example.net>; Wed, 10 Jun 2026 09:14:52 -0700
DKIM-Signature: v=1; a=rsa-sha256; c=relaxed/relaxed; s=sel1; d=mail.example.com;
 h=Reply-To:To:Subject:Message-ID:Content-Type:Date:From:
 MIME-Version; i=survey@mail.example.com;
 bh=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=;
 b=AbCdEf12AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
   BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB==
List-Unsubscribe-Post: List-Unsubscribe=One-Click
Reply-To: survey@mail.example.com
To: recipient@example.net
Subject: {BRACKET_SUBJECT}
Message-ID: {BRACKET_MESSAGE_ID}
Content-Type: multipart/alternative; boundary="==mix-Part.00000001_abcdefghijklmnop"
Date: Wed, 10 Jun 2026 12:14:30 -0400
List-Unsubscribe: <https://unsub.example.com/abc-123>
X-MTA-Instance: abcdefgh_123456
From: {BRACKET_DISPLAY_NAME} <[survey@mail.example.com]>
MIME-Version: 1.0
Status: R

--==mix-Part.00000001_abcdefghijklmnop
Content-Type: text/plain; charset="UTF-8"

Please tell us about your widgets.

--==mix-Part.00000001_abcdefghijklmnop
Content-Type: text/html; charset="UTF-8"

<!DOCTYPE html>
<html><body>
<div style="width:0;height:0;overflow:hidden">Filler text for the preview pane.</div>
<p>Please tell us about your widgets.</p>
<img src="http://track.example.com/p.gif" width="1" height="1" alt="">
</body></html>

--==mix-Part.00000001_abcdefghijklmnop--

""")


EXCHANGE_SUBJECT = "Meeting notes for the planning review"


def exchange_headers() -> bytes:
    """
    A grab-bag of Exchange/Outlook header oddities: empty values, values
    that are a single space, X-MS-* headers packed with ';' and '|', a
    Thread-Index in base64, a folded header whose first line is empty,
    encoded-words in the middle of Authentication-Results, a Date in the
    two-digit-year no-weekday no-zone form, and no Message-ID at all.
    """
    name = _encoded_word("Planning Team – Example")
    return _b(f"""\
From planning@example.com  {ENVELOPE_DATE}
Return-Path: <planning@example.com>
Authentication-Results: mx.example.net;
	dkim=pass (no signature error) header.i=@example.com header.s=s1 header.b=Zz9+Yy8/;
	dmarc=none (Policy up to you. No DMARC record found) header.from={name}
X-MS-Exchange-Organization-SCL: -1
X-MS-Has-Attach:
X-MS-TNEF-Correlator:
X-MS-Exchange-Organization-AuthAs: Internal
X-Microsoft-Antispam: BCL:0;ARA:13230040|366016|376014|1800799024;
X-Microsoft-Antispam-Message-Info:
	=?us-ascii?Q?AbCdEf0123456789=2FGhIjKl+MnOpQrStUvWxYz=3D?=
	=?us-ascii?Q?ZyXwVuTsRqPoNmLkJiHgFeDcBa=3D=3D?=
X-SG-EID:
 =?us-ascii?Q?u001=2EAAAAAAAAAAAAAAAAAAAAAAAAA=2FAAAAAAAAAAA?=
 =?us-ascii?Q?BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB=3D=3D?=
Thread-Topic: {EXCHANGE_SUBJECT}
Thread-Index: AQHcAbCdEfGhIjKlMnOpQrStUvWxYz0123456789==
Content-Language: en-US
X-MS-Exchange-Transport-CrossTenantHeadersStamped: AB1PR01MB0001
Date: 07 Jun 26 11:42:05
From: {name} <planning@example.com>
To: recipient@example.net
Subject: {EXCHANGE_SUBJECT}
Reply-To: planning@example.com
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="Mail.Boundary.EXAMPLE0001"

--Mail.Boundary.EXAMPLE0001
Content-Type: text/html; charset=UTF-8
Content-Transfer-Encoding: quoted-printable

<table border=3D"0" cellpadding=3D"0" style=3D"width: 130=
7px;" width=3D"650"><tr><td>Notes are attached.</td></tr></table>

--Mail.Boundary.EXAMPLE0001--
""")


# ---------------------------------------------------------------------------
# UTF-8 where the declared charset says otherwise (or nothing)
# ---------------------------------------------------------------------------

UNDECLARED_UTF8_SUBJECT = "Puzzle kits for rainy days \U0001F9EA"


def utf8_in_ascii_part() -> bytes:
    """
    The Subject is an encoded-word carrying a 4-byte emoji; the text/plain
    part is declared charset="us-ascii" with Content-Transfer-Encoding 7bit
    but contains raw UTF-8 bullets, and the HTML <meta> claims UTF-8 while
    the MIME header claims us-ascii.
    """
    return _b(f"""\
From news@shop.example.com  {ENVELOPE_DATE}
Return-Path: <news@shop.example.com>
X-Spam-Status: No, score=-1.0 required=5.0 tests=HTML_MESSAGE,
	PP_MIME_FAKE_ASCII_TEXT autolearn=no version=3.4.6
From: "Example Shop" <news@shop.example.com>
Reply-To: "Example Shop" <reply+000000_000000@shop.example.com>
To: <recipient@example.net>
Date: Tue, 02 Jun 2026 08:21:44 -0400
Subject: {_encoded_word(UNDECLARED_UTF8_SUBJECT)}
X-Auto-Response-Suppress: OOF
Mime-Version: 1.0
Content-Type: multipart/mixed; boundary="==0000000001_MIXED=="
Message-ID: <0.0.0.1.ABCDEF.1@shop.example.com>

--==0000000001_MIXED==
Content-Type: multipart/alternative; boundary="==0000000001=="

This is a multipart message in MIME format.

--==0000000001==
Content-Type: text/plain; charset="us-ascii"
Content-Transfer-Encoding: 7bit

Puzzles https://shop.example.com/a
•
Board games https://shop.example.com/b
•
Odds — and ends sale https://shop.example.com/c

--==0000000001==
Content-Type: text/html; charset="us-ascii"
Content-Transfer-Encoding: 7bit

<html><head><meta content="text/html; charset=UTF-8" http-equiv="Content-Type"></head>
<body><a href="https://shop.example.com/a">Puzzles</a> &bull; café • naïve</body></html>

--==0000000001==--

--==0000000001_MIXED==--
""")


LATIN1_DECLARED_PREVIEW = "the club’s volunteers"


def utf8_in_latin1_part() -> bytes:
    """A part declared iso-8859-1 / 8bit whose bytes are actually UTF-8."""
    return _b(f"""\
From notices@example.org  {ENVELOPE_DATE}
From: "Example Association" <notices@example.org>
To: recipient@example.net
Subject: Garden plot reminder
Date: Fri, 05 Jun 2026 17:33:10 +0000 (UTC)
Message-Id: <notice-0001@example.org>
MIME-Version: 1.0
Content-Type: text/plain; charset=iso-8859-1
Content-Transfer-Encoding: 8bit

Preview: {LATIN1_DECLARED_PREVIEW} will tidy the shared beds on Sunday.
Bring gloves – tools are provided.
""")


RAW_UTF8_FROM_NAME = "Maple’s Corner Shop"
RAW_UTF8_SUBJECT = "Your Maple’s receipt — thanks for visiting"


def utf8_headers_and_odd_boundary() -> bytes:
    """
    Raw (un-encoded) UTF-8 in From and Subject, with the From address
    folded onto a continuation line; an encoded-word glued to '=' inside
    Authentication-Results; a boundary containing '=', '_', '?' and ':';
    and Content-Type parameters folded onto continuation lines.  Body
    parts are 8bit UTF-8 and include U+2011 (non-breaking hyphen).
    """
    return _b(f"""\
From bounce-ABCDEF@bounce.example.com  Mon Jun  1 15:02:47 2026
Return-Path: <bounce-ABCDEF@bounce.example.com>
Authentication-Results: mx.example.net;
	dmarc=none (Policy up to you. No DMARC record found)
	header.from=={_encoded_word(RAW_UTF8_FROM_NAME)}
From: {RAW_UTF8_FROM_NAME}
 <store@e.example.com>
To: <recipient+store@example.net>
Subject: {RAW_UTF8_SUBJECT}
Date: Mon, 01 Jun 2026 16:02:46 -0600
MIME-Version: 1.0
Reply-To: "Store" <reply-ABCDEF@e.example.com>
Message-ID: <00000000-0000-4000-8000-000000000000@mta.example.local>
Content-Type: multipart/alternative;
	boundary="Qk7vT0pa9mXe=_?:"

This is a multi-part message in MIME format.

--Qk7vT0pa9mXe=_?:
Content-Type: text/plain;
	charset="utf-8"
Content-Transfer-Encoding: 8bit

(C) 2026 Maple’s. See example.com/returns‑policy.

--Qk7vT0pa9mXe=_?:
Content-Type: text/html;
	charset="utf-8"
Content-Transfer-Encoding: 8bit

<html><body><p>Maple’s © 2026 — returns‑policy</p></body></html>

--Qk7vT0pa9mXe=_?:--
""")


def invalid_utf8_header() -> bytes:
    """
    Header and body bytes that are not valid UTF-8 at all (Latin-1 0xE9,
    a stray 0xFF), with no charset declared anywhere.  Parsing must still
    produce *something* and the bytes must reach Gmail untouched.
    """
    return (
        f"From legacy@example.org  {ENVELOPE_DATE}\n".encode()
        + b"From: Ren\xe9 Example <legacy@example.org>\n"
        + b"To: recipient@example.net\n"
        + b"Subject: Caf\xe9 menu \xff update\n"
        + b"Date: Tue, 12 May 2026 06:01:37 +0000\n"
        + b"\n"
        + b"Soup du jour: cr\xe8me br\xfbl\xe9e.\n"
    )


# ---------------------------------------------------------------------------
# Several messages in one mbox
# ---------------------------------------------------------------------------

def _plain(sender, subject, body, *, envelope_date=ENVELOPE_DATE):
    return (
        f"From {sender}  {envelope_date}\n"
        f"From: <{sender}>\n"
        f"To: recipient@example.net\n"
        f"Subject: {subject}\n"
        f"Date: Tue, 12 May 2026 06:01:37 +0000\n"
        f"Message-ID: <{subject.replace(' ', '-').lower()}@example.com>\n"
        f"\n{body}\n"
    )


def spam_report(sender, subject, inner_body) -> str:
    """
    A SpamAssassin-style report: the outer message is a fresh
    multipart/mixed whose second part is the original as message/rfc822,
    with its own (possibly contradictory) Authentication-Results.
    """
    return f"""\
From {sender}  {ENVELOPE_DATE}
Received: from localhost by spamfilter.example.net
	with SpamAssassin (version 3.4.6);
	Fri, 05 Jun 2026 10:33:12 -0700
From: "Example Sender, Inc." <{sender}>
To: recipient@example.net
Subject: {subject}
Date: Fri, 05 Jun 2026 17:33:10 +0000 (UTC)
X-Spam-Flag: YES
X-Spam-Status: Yes, score=5.8 required=5.0 tests=SPF_FAIL,INVALID_DATE
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="----------=_00000000.REPORT01"

This is a multi-part message in MIME format.

------------=_00000000.REPORT01
Content-Type: text/plain; charset=iso-8859-1
Content-Disposition: inline
Content-Transfer-Encoding: 8bit

Spam detection software has identified this incoming email as possible
spam.  Content preview:  the newsletter’s update [...]

------------=_00000000.REPORT01
Content-Type: message/rfc822; x-spam-type=original
Content-Description: original message before SpamAssassin
Content-Disposition: attachment
Content-Transfer-Encoding: 8bit

Return-Path: <{sender}>
Authentication-Results: mx.example.net;
	spf=fail (mx.example.net: domain of example.com does not designate
	2001:db8::1 as permitted sender) smtp.mailfrom={sender};
	dmarc=fail (Policy says to reject message) header.from=example.com
From: {sender}
To: recipient@example.net
Subject: {subject}
Date: 07 Jun 26 11:42:05
Mime-Version: 1.0
Content-Type: text/html; charset=UTF-8
Content-Transfer-Encoding: quoted-printable

<p>{inner_body}</p>
<p>Do not reply to this message.</=
p>

------------=_00000000.REPORT01--

"""


MBOX_SUBJECTS = [
    "First report about a newsletter",
    "Second report about an invoice",
    "Plain third message",
    "Fourth message with tricky body",
]

TRICKY_BODY_LINES = [
    ">From the archives: a line that was quoted by the MDA.",
    "Mail From someone else is mentioned mid-line.",
    ">>From a doubly quoted line.",
]


def multi_message_parts() -> list[bytes]:
    """
    Four messages: two SpamAssassin reports wrapping message/rfc822
    originals, one plain message, and one whose body contains ">From "
    quoted lines and "From " in mid-line - none of which may split it.
    Each starts with its mbox envelope line.
    """
    parts = [
        spam_report("noreply@example.com", MBOX_SUBJECTS[0],
                    "This month’s newsletter is attached."),
        spam_report("noreply@example.org", MBOX_SUBJECTS[1],
                    "Invoice 0042 is ready to view."),
        _plain("alice@example.com", MBOX_SUBJECTS[2], "Short and simple."),
        _plain("bob@example.net", MBOX_SUBJECTS[3],
               "\n".join(TRICKY_BODY_LINES)),
    ]
    return [part.encode("utf-8") for part in parts]


def multi_message_mbox() -> bytes:
    """The parts above as one mbox: a blank line before each "From "."""
    return b"\n".join(multi_message_parts())


# Everything that should go through a single-message delivery cleanly.
SINGLE_MESSAGES = {
    "bracketed_ms_headers": bracketed_ms_headers,
    "exchange_headers": exchange_headers,
    "utf8_in_ascii_part": utf8_in_ascii_part,
    "utf8_in_latin1_part": utf8_in_latin1_part,
    "utf8_headers_and_odd_boundary": utf8_headers_and_odd_boundary,
    "invalid_utf8_header": invalid_utf8_header,
}
