#!/usr/bin/env python3
"""UDP echo for the VPN routing test.

serve ADDRESS PORT answers every datagram with "seen <address of the sender>".
ask ADDRESS PORT sends one datagram, prints the answer and exits with 0, or
exits with 1 when there is no answer.
"""

import socket

import vpn_echo_common


def serve(address, port):
    """Answer datagrams until the process is killed."""
    with socket.socket(vpn_echo_common.family(address), socket.SOCK_DGRAM) as sock:
        sock.bind((address, port))
        while True:
            _data, peer = sock.recvfrom(512)
            sock.sendto(("seen " + peer[0]).encode(), peer)


def ask(address, port):
    """Send a datagram up to three times and print the answer."""
    with socket.socket(vpn_echo_common.family(address), socket.SOCK_DGRAM) as sock:
        sock.settimeout(3)
        for _attempt in range(3):
            sock.sendto(b"x", (address, port))
            try:
                data, _peer = sock.recvfrom(512)
            except socket.timeout:
                continue
            print(data.decode())
            return 0
    return vpn_echo_common.no_answer("udp", address, port)


if __name__ == "__main__":
    vpn_echo_common.run(__doc__, serve, ask)
