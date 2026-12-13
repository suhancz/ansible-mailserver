#!/usr/bin/env python3.12
"""Logs in with su or changes a password with passwd through PAM.

Used by tests/sssd_integration.sh. The command runs as the user nobody, so
that su asks for the password and the PAM stack (pam_sss) checks it.

Usage: sssd_passwd.py USER CURRENT_PASSWORD [NEW_PASSWORD]

With a new password the program runs passwd as the user, without it su -c true.
The exit status is the one of the command; 1 if it hangs or asks for
something unknown.
"""

import sys

import pexpect

CURRENT = 0
RETYPE = 1
NEW = 2
SU = 3
PROMPTS = [
    r"(?i)current[^:\r\n]*password:",
    r"(?i)(retype|re-?enter)[^:\r\n]*password:",
    r"(?i)new[^:\r\n]*password:",
    r"(?i)password:",
    pexpect.EOF,
    pexpect.TIMEOUT,
]


def main():
    """Run su or passwd for the user and return the exit status."""
    user, current = sys.argv[1], sys.argv[2]
    new = sys.argv[3] if len(sys.argv) > 3 else None
    command = "passwd" if new is not None else "true"
    child = pexpect.spawn(
        "runuser",
        ["-u", "nobody", "--", "su", user, "-c", command],
        encoding="utf-8",
        timeout=60,
    )
    # The terminal does not echo the passwords, so the log has none
    child.logfile_read = sys.stdout
    for _ in range(12):
        index = child.expect(PROMPTS)
        if index in (CURRENT, SU):
            child.sendline(current)
        elif index in (RETYPE, NEW):
            child.sendline(new if new is not None else "")
        elif index == len(PROMPTS) - 1:
            child.close(force=True)
            return 1
        else:
            break
    child.close()
    return child.exitstatus if child.exitstatus is not None else 1


if __name__ == "__main__":
    sys.exit(main())
