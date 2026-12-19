"""Tests of the fail2ban filter for the JSON log of MongoDB.

The filter files/fail2ban/mongodb-auth-json.conf reads the line that MongoDB
4.4 and later write for a failed login. fail2ban is not needed here: the test
reads the failregex of the file, replaces <ADDR> by a pattern for an IPv4 or
IPv6 address (a simple stand-in for the one of fail2ban) and applies it to
sample lines. The real filter is run by fail2ban-regex in the container job
(tests/fail2ban_samples.sh).

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILTER = ROOT / "files" / "fail2ban" / "mongodb-auth-json.conf"
ADDRESS = r"(?P<host>\d{1,3}(?:\.\d{1,3}){3}|[0-9a-fA-F:]*:[0-9a-fA-F:]+)"
DATE = '{"t":{"$date":"2026-12-20T00:10:00.000+00:00"},'


def failregex():
    """The compiled failregex of the filter, with <ADDR> replaced."""
    for line in FILTER.read_text(encoding="utf-8").splitlines():
        if line.startswith("failregex = "):
            pattern = line[len("failregex = ") :].replace("<ADDR>", ADDRESS)
            return re.compile(pattern)
    raise AssertionError("no failregex in the filter")


# The line that MongoDB writes first when the user is unknown (id 20251, from
# a MongoDB log of 2024): it has the user but no address, so it cannot be
# counted; the line of the failed login that follows it has the address.
UNKNOWN_USER = (
    '{"t":{"$date":"2024-04-30T13:54:00.634+02:00"},"s":"I", "c":"ACCESS", '
    '"id":20251, "ctx":"conn117","msg":"Supported SASL mechanisms requested '
    'for unknown user","attr":{"user":{"user":"ci-nosuchuser","db":"admin"}}}'
)
UNKNOWN_ERROR = (
    'UserNotFound: Could not find user \\"ci-nosuchuser\\" for db \\"admin\\"'
)


def failed_login(
    remote,
    name="ci-nosuchuser",
    spaces="",
    error="AuthenticationFailed: SCRAM authentication failed",
):
    """The line of a failed login (id 20249) from the remote address."""
    return (
        DATE
        + f'"s":"I",{spaces}"c":"ACCESS",{spaces}"id":20249,{spaces}'
        + '"ctx":"conn187","msg":"Authentication failed","attr":{'
        + '"mechanism":"SCRAM-SHA-256",'
        + f'"principalName":"{name}","authenticationDatabase":"admin",'
        + f'"remote":"{remote}","extraInfo":{{}},'
        + f'"error":"{error}"}}}}'
    )


class MongodbFilterTest(unittest.TestCase):
    """What the filter matches and what it leaves."""

    def test_a_failed_login_gives_the_address(self):
        """The address of attr.remote, without the port."""
        match = failregex().search(failed_login("192.0.2.10:60054"))
        self.assertIsNotNone(match)
        self.assertEqual(match.group("host"), "192.0.2.10")

    def test_the_spaces_that_mongodb_writes_are_allowed(self):
        """MongoDB pads the keys of the line with spaces."""
        match = failregex().search(failed_login("192.0.2.10:1", spaces="  "))
        self.assertIsNotNone(match)

    def test_an_ipv6_address_with_brackets(self):
        """The brackets around an IPv6 address are not part of it."""
        match = failregex().search(failed_login("[2001:db8::5]:4000"))
        self.assertIsNotNone(match)
        self.assertEqual(match.group("host"), "2001:db8::5")

    def test_a_user_name_cannot_fake_the_address(self):
        """A quote in a name is escaped in the JSON, so it makes no key."""
        name = 'evil\\"remote\\":\\"203.0.113.9:1'
        match = failregex().search(failed_login("192.0.2.10:1", name=name))
        self.assertIsNotNone(match)
        self.assertEqual(match.group("host"), "192.0.2.10")

    def test_a_login_of_an_unknown_user_is_a_failure_with_the_address(self):
        """The failed login of a user that does not exist counts like any other."""
        line = failed_login("192.0.2.10:60054", error=UNKNOWN_ERROR)
        match = failregex().search(line)
        self.assertIsNotNone(match)
        self.assertEqual(match.group("host"), "192.0.2.10")

    def test_the_line_about_an_unknown_user_has_no_address_and_is_left(self):
        """Only the failed login that follows it is counted, not this line."""
        self.assertIsNone(failregex().search(UNKNOWN_USER))

    def test_an_unknown_user_is_counted_once_per_attempt(self):
        """The two lines of one attempt give one failure, not two."""
        lines = [UNKNOWN_USER, failed_login("192.0.2.10:1", error=UNKNOWN_ERROR)]
        hits = [line for line in lines if failregex().search(line)]
        self.assertEqual(len(hits), 1)

    def test_other_lines_do_not_match(self):
        """A good login, a new connection and other messages are left."""
        others = (
            DATE
            + '"s":"I","c":"ACCESS","id":20250,"ctx":"conn1",'
            + '"msg":"Authentication succeeded","attr":{'
            + '"principalName":"a","remote":"192.0.2.10:1"}}',
            DATE
            + '"s":"I","c":"NETWORK","id":22943,"ctx":"listener",'
            + '"msg":"Connection accepted","attr":{"remote":"192.0.2.10:1"}}',
            "Dec 20 00:10:00 host sshd[1]: Failed password for root",
        )
        for line in others:
            with self.subTest(line=line[:60]):
                self.assertIsNone(failregex().search(line))


if __name__ == "__main__":
    unittest.main()
