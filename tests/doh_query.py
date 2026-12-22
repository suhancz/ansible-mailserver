#!/usr/bin/env python3
"""The two ends of a DNS over HTTPS query for tests/container_deploy.sh.

build NAME TYPE   writes the DNS message of a question (RFC 8484, POST) to
                  stdout
show              reads a DNS message from stdin and prints it like dig does
                  with +noall +comments +answer: the status, the flags and the
                  answers, so that the checks of the DNS views read the DoH
                  answers the same way as those of UDP and TCP.

Only the types that the tests ask for are decoded (A, AAAA, CNAME, NS, TXT);
the others are printed with their number.
"""

import socket
import struct
import sys

TYPES = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "TXT": 16, "AAAA": 28, "CAA": 257}
NAMES = {number: name for name, number in TYPES.items()}
RCODES = {
    0: "NOERROR",
    1: "FORMERR",
    2: "SERVFAIL",
    3: "NXDOMAIN",
    4: "NOTIMP",
    5: "REFUSED",
}


def build(name, rtype):
    """The message of one question with the RD flag."""
    message = struct.pack(">HHHHHH", 1, 0x0100, 1, 0, 0, 0)
    for label in name.rstrip(".").split("."):
        message += bytes([len(label)]) + label.encode("ascii")
    return message + b"\0" + struct.pack(">HH", TYPES[rtype], 1)


def read_name(message, offset):
    """A name at an offset, with compression; returns it and the next offset."""
    labels = []
    end = None
    while True:
        length = message[offset]
        if length & 0xC0 == 0xC0:
            if end is None:
                end = offset + 2
            offset = ((length & 0x3F) << 8) | message[offset + 1]
            continue
        offset += 1
        if length == 0:
            break
        labels.append(message[offset : offset + length].decode("ascii", "replace"))
        offset += length
    return ".".join(labels) + ".", (offset if end is None else end)


def rdata_text(message, rtype, start, length):
    """The data of a record as text."""
    data = message[start : start + length]
    if rtype == TYPES["A"]:
        return socket.inet_ntop(socket.AF_INET, data)
    if rtype == TYPES["AAAA"]:
        return socket.inet_ntop(socket.AF_INET6, data)
    if rtype in (TYPES["CNAME"], TYPES["NS"]):
        return read_name(message, start)[0]
    if rtype == TYPES["TXT"]:
        parts = []
        position = 0
        while position < len(data):
            size = data[position]
            parts.append(
                data[position + 1 : position + 1 + size].decode("ascii", "replace")
            )
            position += 1 + size
        return " ".join('"' + part + '"' for part in parts)
    return f"({length} bytes)"


def flag_names(flags):
    """The names of the header flags that dig prints."""
    return [
        word
        for bit, word in (
            (0x8000, "qr"),
            (0x0400, "aa"),
            (0x0200, "tc"),
            (0x0100, "rd"),
            (0x0080, "ra"),
        )
        if flags & bit
    ]


def print_record(message, offset):
    """Print one answer record; returns the offset after it."""
    owner, offset = read_name(message, offset)
    rtype, _klass, ttl, length = struct.unpack(">HHIH", message[offset : offset + 10])
    offset += 10
    text = rdata_text(message, rtype, offset, length)
    print(f"{owner}\t{ttl}\tIN\t{NAMES.get(rtype, rtype)}\t{text}")
    return offset + length


def show(message):
    """Print the header comments and the answers of a message."""
    ident, flags, questions, answers, _authority, _extra = struct.unpack(
        ">HHHHHH", message[:12]
    )
    print(
        f";; ->>HEADER<<- opcode: QUERY, status: {RCODES.get(flags & 15, flags & 15)}, id: {ident}"
    )
    print(
        f";; flags: {' '.join(flag_names(flags))}; QUERY: {questions}, ANSWER: {answers}"
    )
    offset = 12
    for _ in range(questions):
        _name, offset = read_name(message, offset)
        offset += 4
    for _ in range(answers):
        offset = print_record(message, offset)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "build":
        sys.stdout.buffer.write(build(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) == 2 and sys.argv[1] == "show":
        show(sys.stdin.buffer.read())
    else:
        print(__doc__)
        sys.exit(2)
