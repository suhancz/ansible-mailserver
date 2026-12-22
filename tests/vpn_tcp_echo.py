#!/usr/bin/env python3
"""TCP echo for the VPN routing test (the port of DNS over HTTPS).

serve ADDRESS PORT answers every connection with "seen <address of the peer>".
ask ADDRESS PORT connects, prints the answer and exits with 0, or exits with 1
when the connection or the answer fails. The address that the server sees is
the one that Apache hands to DNSDist as the source of a DoH query, so it must
be the VPN address of the client.
"""

import socket
import sys


def _family(address):
    return socket.AF_INET6 if ":" in address else socket.AF_INET


def serve(address, port):
    """Answer connections until the process is killed."""
    with socket.socket(_family(address), socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((address, port))
        sock.listen(8)
        while True:
            conn, peer = sock.accept()
            with conn:
                conn.sendall(("seen " + peer[0] + "\n").encode())


def ask(address, port):
    """Connect up to three times and print the answer."""
    for _attempt in range(3):
        try:
            with socket.create_connection((address, port), timeout=3) as sock:
                sock.settimeout(3)
                data = sock.recv(512)
        except OSError:
            continue
        print(data.decode().strip())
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
