#!/usr/bin/env python3
"""UDP echo for the VPN routing test.

serve ADDRESS PORT answers every datagram with "seen <address of the sender>".
ask ADDRESS PORT sends one datagram, prints the answer and exits with 0, or
exits with 1 when there is no answer.
"""

import socket
import sys


def _family(address):
    return socket.AF_INET6 if ":" in address else socket.AF_INET


def serve(address, port):
    """Answer datagrams until the process is killed."""
    with socket.socket(_family(address), socket.SOCK_DGRAM) as sock:
        sock.bind((address, port))
        while True:
            _data, peer = sock.recvfrom(512)
            sock.sendto(("seen " + peer[0]).encode(), peer)


def ask(address, port):
    """Send a datagram up to three times and print the answer."""
    with socket.socket(_family(address), socket.SOCK_DGRAM) as sock:
        sock.settimeout(3)
        for _attempt in range(3):
            sock.sendto(b"x", (address, port))
            try:
                data, _peer = sock.recvfrom(512)
            except socket.timeout:
                continue
            print(data.decode())
            return 0
    print(f"no answer from {address} port {port}")
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("serve", "ask"):
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] == "serve":
        serve(sys.argv[2], int(sys.argv[3]))
    else:
        sys.exit(ask(sys.argv[2], int(sys.argv[3])))
