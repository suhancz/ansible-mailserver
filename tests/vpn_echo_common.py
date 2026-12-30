"""Shared parts of the echo programs of the VPN routing test.

tests/vpn_tcp_echo.py and tests/vpn_udp_echo.py import this module from their own
folder, so the test script runs them by path as before.
"""

import socket
import sys


def family(address):
    """The socket family of an IPv4 or IPv6 address."""
    return socket.AF_INET6 if ":" in address else socket.AF_INET


def no_answer(protocol, address, port):
    """Report that nothing answered and return the exit code 1."""
    print(f"no answer from {address} port {port} ({protocol})")
    return 1


def run(usage, serve, ask):
    """Run "serve ADDRESS PORT" or "ask ADDRESS PORT" from the command line.

    Exits with 2 and prints the usage text for other arguments, otherwise with
    the result of ask (or never, for serve).
    """
    if len(sys.argv) != 4 or sys.argv[1] not in ("serve", "ask"):
        print(usage)
        sys.exit(2)
    if sys.argv[1] == "serve":
        serve(sys.argv[2], int(sys.argv[3]))
    else:
        sys.exit(ask(sys.argv[2], int(sys.argv[3])))
