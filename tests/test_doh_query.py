"""Tests of tests/doh_query.py, the DoH client of the DNS views checks."""

import contextlib
import io
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doh_query  # noqa: E402  pylint: disable=wrong-import-position


def shown(message):
    """What show prints for a message."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        doh_query.show(message)
    return out.getvalue()


def name_bytes(name):
    """A name in the wire format, without compression."""
    wire = b""
    for label in name.rstrip(".").split("."):
        wire += bytes([len(label)]) + label.encode()
    return wire + b"\0"


class DohQueryTest(unittest.TestCase):
    """The question that is sent and the answer that is read."""

    def test_the_question_has_the_name_the_type_and_the_rd_flag(self):
        """A question is a header with one question and the RD flag."""
        message = doh_query.build("dns-views.vpn.mailserver-ci.org", "A")
        ident, flags, questions, *_rest = struct.unpack(">HHHHHH", message[:12])
        self.assertEqual((ident, flags, questions), (1, 0x0100, 1))
        self.assertIn(name_bytes("dns-views.vpn.mailserver-ci.org"), message)
        self.assertEqual(message[-4:], struct.pack(">HH", 1, 1))

    def test_the_flags_and_the_status_are_printed_like_dig(self):
        """The checks read 'status: X' and 'flags: ... aa' and '... ra'."""
        for flags, status, words in (
            (0x8000 | 0x0400 | 0x0100, "NOERROR", ("aa", "rd")),
            (0x8000 | 0x0100 | 0x0080 | 5, "REFUSED", ("ra", "rd")),
        ):
            with self.subTest(status=status):
                message = struct.pack(">HHHHHH", 7, flags, 0, 0, 0, 0)
                text = shown(message)
                self.assertIn(f"status: {status}", text)
                for word in words:
                    self.assertRegex(text, rf"flags:[a-z ]* {word}[ ;]")
        refused = shown(struct.pack(">HHHHHH", 7, 0x8000 | 5, 0, 0, 0, 0))
        self.assertNotRegex(refused, r"flags:[a-z ]* aa[ ;]")

    def test_an_address_a_cname_and_a_text_are_decoded(self):
        """A, CNAME with a compressed name and TXT answers read as text."""
        question = name_bytes("a.example.org") + struct.pack(">HH", 1, 1)
        header = struct.pack(">HHHHHH", 9, 0x8400, 1, 3, 0, 0)
        a_record = (
            b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + bytes([10, 99, 0, 1])
        )
        cname = b"\xc0\x0c" + struct.pack(">HHIH", 5, 1, 60, 2) + b"\xc0\x0c"
        txt_data = bytes([10]) + b"views-test"
        txt = b"\xc0\x0c" + struct.pack(">HHIH", 16, 1, 60, len(txt_data)) + txt_data
        text = shown(header + question + a_record + cname + txt)
        self.assertIn("IN\tA\t10.99.0.1", text)
        self.assertRegex(text, r"IN\tCNAME\ta\.example\.org\.")
        self.assertIn('IN\tTXT\t"views-test"', text)


if __name__ == "__main__":
    unittest.main()
