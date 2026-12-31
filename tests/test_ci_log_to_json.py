"""Tests of tests/ci_log_to_json.py."""

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import ci_log_to_json  # noqa: E402  pylint: disable=wrong-import-position

SAMPLE = """result of all tests: failure
tested commit: 0123abc
run: https://example.test/run/1

=== Excerpt: failures and recap ===
12:fatal: [host]: FAILED! => {}

=== Full log (masked) ===
TASK [role : Install packages] ***
fatal: [host]: FAILED! => {"msg": "no route"}
host                       : ok=3    changed=1    unreachable=0    failed=1
systemd state: running
##### STAGE: setup
plain line
"""


class ConvertTest(unittest.TestCase):
    """The structure of the converted document."""

    def setUp(self):
        self.document = ci_log_to_json.convert(SAMPLE, "test.log")

    def test_meta(self):
        """The header lines become the meta dict."""
        self.assertEqual(self.document["meta"]["tested commit"], "0123abc")
        self.assertEqual(self.document["meta"]["result of all tests"], "failure")

    def test_events(self):
        """Tasks, failures, recaps, states and stages are events."""
        kinds = [event["kind"] for event in self.document["events"]]
        self.assertEqual(kinds, ["task", "fatal", "recap", "systemd_state", "stage"])
        recap = self.document["events"][2]
        self.assertEqual(recap["failed"], 1)
        self.assertEqual(recap["ok"], 3)

    def test_summary(self):
        """The summary counts the events and notes the failure."""
        self.assertTrue(self.document["summary"]["failed"])
        self.assertEqual(self.document["summary"]["events"]["fatal"], 1)

    def test_failures(self):
        """The summary lists the failure events and the task before them."""
        summary = self.document["summary"]
        kinds = [event["kind"] for event in summary["failures"]]
        self.assertEqual(kinds, ["fatal", "recap"])
        self.assertEqual(summary["failures"][0]["task"], "role : Install packages")
        self.assertEqual(summary["failed_tasks"], ["role : Install packages"])
        self.assertEqual(list(summary)[:3], ["failed", "failed_tasks", "failures"])

    def test_failures_come_first(self):
        """A fatal event comes before an error that stands earlier in the log."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "TASK [a : first] ***\n[ERROR]: Task failed: rescued\n"
            "TASK [a : second] ***\nfatal: [host]: FAILED! => {}\n"
        )
        summary = ci_log_to_json.convert(text, "e.log")["summary"]
        kinds = [event["kind"] for event in summary["failures"]]
        self.assertEqual(kinds, ["fatal", "error"])
        self.assertEqual(summary["failures"][1]["task"], "a : first")
        self.assertEqual(summary["failed_tasks"], ["a : second"])

    def test_rescued_failure_is_no_failure(self):
        """A fatal line that the recap does not count is not a failure."""
        text = (
            "result: success\n\n=== Full log ===\n"
            "TASK [a : check] ***\n"
            "[ERROR]: Task failed: Action failed: refused\n"
            'fatal: [localhost]: FAILED! => {"msg": "refused"}\n'
            "TASK [a : after] ***\n"
            "localhost                  : ok=5    changed=0    unreachable=0"
            "    failed=0    skipped=1    rescued=1    ignored=0\n"
        )
        summary = ci_log_to_json.convert(text, "r.log")["summary"]
        self.assertFalse(summary["failed"])
        self.assertEqual(summary["failures"], [])
        self.assertEqual(summary["failed_tasks"], [])
        self.assertEqual(summary["rescued_failures"], 1)
        self.assertEqual(summary["events"]["fatal"], 1)

    def test_failure_with_recap_still_fails(self):
        """A rescued failure does not hide a failure that the recap counts."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "TASK [a : check] ***\n"
            'fatal: [localhost]: FAILED! => {"msg": "refused"}\n'
            "TASK [a : real] ***\n"
            'fatal: [localhost]: FAILED! => {"msg": "broken"}\n'
            "localhost                  : ok=5    changed=0    unreachable=0"
            "    failed=1    skipped=0    rescued=1    ignored=0\n"
        )
        summary = ci_log_to_json.convert(text, "f.log")["summary"]
        self.assertTrue(summary["failed"])
        self.assertEqual(summary["rescued_failures"], 0)
        self.assertEqual(summary["failed_tasks"], ["a : check", "a : real"])

    def test_unreachable_host_fails(self):
        """An unreachable host in the recap is a failure."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "TASK [a : b] ***\n"
            "localhost                  : ok=1    changed=0    unreachable=1"
            "    failed=0\n"
        )
        summary = ci_log_to_json.convert(text, "u.log")["summary"]
        self.assertTrue(summary["failed"])

    def test_failed_stage(self):
        """A failed check of a test script is a failure of the summary."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "TASK [a : b] ***\n"
            "##### dns-views: ok first\n"
            "##### dns-views: FAILED second: expected x, got: status: SERVFAIL\n"
        )
        summary = ci_log_to_json.convert(text, "s.log")["summary"]
        self.assertTrue(summary["failed"])
        self.assertEqual(summary["events"]["failed_stage"], 1)
        self.assertEqual(summary["events"]["stage"], 1)
        failure = summary["failures"][0]
        self.assertEqual(failure["kind"], "failed_stage")
        self.assertEqual(
            failure["name"],
            "dns-views: FAILED second: expected x, got: status: SERVFAIL",
        )
        self.assertEqual(failure["task"], "a : b")
        self.assertEqual(summary["failed_tasks"], [])

    def test_failure_text_is_cut(self):
        """The text and the name of a failure are short; the event keeps more."""
        line = "##### dns-views: FAILED long: " + "x" * 400
        text = f"result: failure\n\n=== Full log ===\nTASK [a : b] ***\n{line}\n"
        document = ci_log_to_json.convert(text, "l.log")
        failure = document["summary"]["failures"][0]
        limit = ci_log_to_json.FAILURE_TEXT_LIMIT
        self.assertEqual(len(failure["name"]), limit)
        self.assertEqual(len(failure["text"]), limit)
        event = [e for e in document["events"] if e["kind"] == "failed_stage"][0]
        self.assertGreater(len(event["text"]), limit)

    def test_fatal_details(self):
        """A fatal event keeps rc, msg and stderr beyond the limit of its text."""
        command = " ".join(["-d x.test"] * 100)
        line = (
            'fatal: [host]: FAILED! => {"cmd": "' + command + '", '
            '"msg": "non-zero return code", "rc": 1, '
            '"stderr": "No help topic for \\"x.test\\"\\nsecond line", '
            '"stderr_lines": ["a"], "stdout": ""}'
        )
        text = f"result: failure\n\n=== Full log ===\nTASK [a : b] ***\n{line}\n"
        summary = ci_log_to_json.convert(text, "f.log")["summary"]
        failure = summary["failures"][0]
        self.assertEqual(failure["rc"], 1)
        self.assertEqual(failure["msg"], "non-zero return code")
        self.assertEqual(failure["stderr"], 'No help topic for "x.test"\nsecond line')
        self.assertNotIn("stdout", failure)
        self.assertEqual(len(failure["text"]), ci_log_to_json.FAILURE_TEXT_LIMIT)

    def test_fatal_details_keep_the_end(self):
        """The end of stdout stays, where a command prints its last error."""
        line = (
            'fatal: [host]: FAILED! => {"rc": 1, "stdout": "'
            + "x" * 4000
            + 'last error"}'
        )
        text = f"result: failure\n\n=== Full log ===\nTASK [a : b] ***\n{line}\n"
        failure = ci_log_to_json.convert(text, "g.log")["summary"]["failures"][0]
        self.assertEqual(len(failure["stdout"]), ci_log_to_json.FIELD_LIMIT)
        self.assertTrue(failure["stdout"].endswith("last error"))

    def test_no_failures(self):
        """A log without failures has empty failure lists."""
        text = "result: success\n\n=== Full log ===\nTASK [a : b] ***\n"
        summary = ci_log_to_json.convert(text, "ok.log")["summary"]
        self.assertFalse(summary["failed"])
        self.assertEqual(summary["failures"], [])
        self.assertEqual(summary["failed_tasks"], [])

    def test_failed_result_without_failure_has_the_end_of_the_log(self):
        """The job failed, no event says why: the last task and lines are copied."""
        last = "the step after the deployment ended with exit code 1"
        tail = [f"line {number}" for number in range(120)]
        text = (
            "result of the container deployment: failure\n\n=== Full log ===\n"
            "TASK [a : last] ***\n"
            + "\n".join(tail)
            + "\nlocalhost                  : ok=5    changed=0    unreachable=0"
            "    failed=0\n" + last + "\n"
        )
        summary = ci_log_to_json.convert(text, "t.log")["summary"]
        self.assertFalse(summary["failed"])
        self.assertEqual(summary["last_task"], "a : last")
        found = summary["last_lines"]
        self.assertEqual(len(found), ci_log_to_json.MAX_LAST_LINES)
        self.assertEqual(found[-1], last)
        self.assertEqual(
            list(summary)[:4], ["failed", "failed_tasks", "last_task", "last_lines"]
        )

    def test_passed_result_has_no_end_of_the_log(self):
        """A job that passed, or a failure with events, has no last_lines."""
        ok = "result: success\n\n=== Full log ===\nTASK [a : b] ***\n"
        self.assertNotIn("last_lines", ci_log_to_json.convert(ok, "o.log")["summary"])
        self.assertNotIn("last_lines", self.document["summary"])

    def test_excerpt_dropped(self):
        """The excerpt section is replaced by the events."""
        titles = [section["title"] for section in self.document["sections"]]
        self.assertEqual(titles, ["Full log (masked)"])
        self.assertEqual(
            self.document["summary"]["dropped_sections"],
            ["Excerpt: failures and recap"],
        )

    def test_key_order(self):
        """The small, useful keys come before the long text."""
        self.assertEqual(
            list(self.document),
            ["source", "meta", "summary", "events", "sections"],
        )


class DiagnosticsTest(unittest.TestCase):
    """The optional keys of the summary: the DoH request and the Apache modules."""

    def setUp(self):
        self.document = ci_log_to_json.convert(SAMPLE, "test.log")

    def test_doh_diagnostics(self):
        """The status, the headers and the body bytes of a failed DoH request."""
        title = "testhost: one DoH request from the default source, curl -v"
        text = (
            "result: failure\n\n=== Full log ===\n"
            "##### diagnose: testhost: failed units\n"
            "##### diagnose: < HTTP/1.1 200 before the request\n"
            f"##### diagnose: {title}\n"
            "##### diagnose: < HTTP/2 502\n"
            "##### diagnose: < content-type: text/html; charset=iso-8859-1\n"
            "##### diagnose: * Connection #0 left intact\n"
            "##### diagnose: 0000000   <   !   D   O   C   T   Y   P   E\n"
            "##### diagnose: [proxy_http2:error] AH03365: a made-up error\n"
            "##### diagnose: testhost: plain TCP to port 443 and to port 53\n"
            "##### diagnose: port 443: connect failed (28)\n"
            "##### diagnose: testhost: error log of Apache (last 25 lines)\n"
            "##### diagnose: < HTTP/1.1 200 after the request\n"
        )
        summary = ci_log_to_json.convert(text, "d.log")["summary"]
        self.assertEqual(
            summary["doh_diagnostics"],
            [
                title,
                "< HTTP/2 502",
                "< content-type: text/html; charset=iso-8859-1",
                "0000000   <   !   D   O   C   T   Y   P   E",
                "[proxy_http2:error] AH03365: a made-up error",
                "testhost: plain TCP to port 443 and to port 53",
                "port 443: connect failed (28)",
            ],
        )

    def test_doh_diagnostics_skip_worker_noise(self):
        """The debug lines of the proxy worker initialisation are left out."""
        title = "testhost: one DoH request from the default source"
        noise = (
            "##### diagnose: [proxy:debug] [pid 1:tid 1] proxy_util.c(2270): "
            "AH00925: initializing worker proxy:reverse shared\n"
            "##### diagnose: [proxy:debug] [pid 1:tid 1] proxy_util.c(2341): "
            "AH00927: initializing worker proxy:reverse local\n"
            "##### diagnose: [proxy:debug] [pid 1:tid 1] proxy_util.c(2373): "
            "AH00930: initialized pool in child 1 for (*:80) min=0 max=61\n"
        )
        text = (
            "result: failure\n\n=== Full log ===\n"
            f"##### diagnose: {title}\n"
            + noise
            + "##### diagnose: [proxy_http2:error] AH03365: a made-up error\n"
        )
        summary = ci_log_to_json.convert(text, "n.log")["summary"]
        self.assertEqual(
            summary["doh_diagnostics"],
            [title, "[proxy_http2:error] AH03365: a made-up error"],
        )

    def test_doh_diagnostics_only_when_printed(self):
        """A log without the diagnostics has no such key."""
        self.assertNotIn("doh_diagnostics", self.document["summary"])

    def test_doh_diagnostics_are_capped(self):
        """A long trace does not fill the summary."""
        title = "##### diagnose: testhost: one DoH request from the default source\n"
        text = "result: failure\n\n=== Full log ===\n" + title
        text += "##### diagnose: < x-header: " + "y" * 500 + "\n"
        text += "##### diagnose: < another: header\n" * 200
        found = ci_log_to_json.convert(text, "c.log")["summary"]["doh_diagnostics"]
        self.assertEqual(len(found), ci_log_to_json.MAX_DOH_LINES)
        self.assertEqual(len(found[1]), ci_log_to_json.DOH_LINE_LIMIT)

    def test_host_diagnostics(self):
        """The banned addresses and the loopback requests, all of their lines."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "##### diagnose: testhost: failed units\n"
            "##### diagnose: before the list\n"
            "##### diagnose: testhost: fail2ban banned: [{'sshd': ['10.0.0.9']}]\n"
            "##### diagnose: testhost: listen queue of port 443: Recv-Q 0\n"
            "##### diagnose: \n"
            "##### diagnose: testhost: DoH of DNSDist on the loopback, outside\n"
            "##### diagnose: status: NOERROR\n"
            "##### diagnose: testhost: error log of Apache (last 25 lines)\n"
            "##### diagnose: after the list\n"
        )
        summary = ci_log_to_json.convert(text, "h.log")["summary"]
        self.assertEqual(
            summary["host_diagnostics"],
            [
                "testhost: fail2ban banned: [{'sshd': ['10.0.0.9']}]",
                "testhost: listen queue of port 443: Recv-Q 0",
                "testhost: DoH of DNSDist on the loopback, outside",
                "status: NOERROR",
            ],
        )

    def test_host_diagnostics_only_when_printed(self):
        """A log without the list of banned addresses has no such key."""
        self.assertNotIn("host_diagnostics", self.document["summary"])

    def test_host_diagnostics_are_capped(self):
        """The number of lines and the length of a line are limited."""
        text = "result: failure\n\n=== Full log ===\n"
        text += "##### diagnose: testhost: fail2ban banned: " + "y" * 600 + "\n"
        text += "##### diagnose: a line of the firewall\n" * 200
        found = ci_log_to_json.convert(text, "c.log")["summary"]["host_diagnostics"]
        self.assertEqual(len(found), ci_log_to_json.MAX_HOST_LINES)
        self.assertEqual(len(found[0]), ci_log_to_json.HOST_LINE_LIMIT)

    def test_host_diagnostics_come_before_doh_diagnostics(self):
        """The host state stands first, the Apache lines fill the other key."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "##### diagnose: testhost: one DoH request from the default source\n"
            "##### diagnose: < HTTP/2 502\n"
            "##### diagnose: testhost: fail2ban banned: none\n"
            "##### diagnose: testhost: error log of Apache (last 25 lines)\n"
        )
        summary = ci_log_to_json.convert(text, "b.log")["summary"]
        self.assertEqual(
            list(summary)[:4],
            ["failed", "failed_tasks", "host_diagnostics", "doh_diagnostics"],
        )

    def test_module_checks(self):
        """The report of tasks/httpd.yml and every module of httpd -M."""
        check = (
            "module-check: packages: httpd-2.4.37-1 (AlmaLinux) ; "
            "modules: proxy_module http2_module ; other output: "
        )
        text = (
            "result: failure\n\n=== Full log ===\n"
            f'Dec 23 host mailserver-converge[1]: ok: [localhost] => {{"msg": "{check}"}}\n'
            "##### diagnose:  proxy_module (shared)\n"
            "##### diagnose:  http2_module (shared)\n"
            "##### diagnose:  proxy_module (shared)\n"
            "##### diagnose:  alias_module (shared)\n"
            "##### diagnose:  core_module (static)\n"
            "##### diagnose: Loaded Modules:\n"
        )
        summary = ci_log_to_json.convert(text, "m.log")["summary"]
        self.assertEqual(summary["module_checks"], [check + '"}'])
        self.assertEqual(
            summary["apache_modules"],
            [
                "proxy_module (shared)",
                "http2_module (shared)",
                "alias_module (shared)",
                "core_module (static)",
            ],
        )

    def test_module_checks_only_when_printed(self):
        """A log without them has neither key."""
        self.assertNotIn("module_checks", self.document["summary"])
        self.assertNotIn("apache_modules", self.document["summary"])

    def test_failure_messages(self):
        """The last topic of the ACME diagnostics is copied to the summary."""
        title = "##### acme-host: testhost: msg, stderr and stdout of the failure"
        text = (
            "\n=== Full log ===\n"
            "##### acme-host: testhost: error logs of Apache\n"
            f"{title} (last 10)\n"
            '##### acme-host: "msg": "first"\n'
            '##### acme-host: "stderr": "' + "x" * 5000 + '"\n'
        )
        summary = ci_log_to_json.convert(text, "a.log")["summary"]
        found = summary["failure_messages"]
        self.assertEqual(found[0], '"msg": "first"')
        self.assertEqual(len(found[1]), ci_log_to_json.MESSAGE_LINE_LIMIT)
        self.assertEqual(len(found), 2)

    def test_failure_messages_only_when_printed(self):
        """A log without that topic has no such key."""
        self.assertNotIn("failure_messages", self.document["summary"])

    def test_optional_keys_come_before_failures(self):
        """A long list of failures does not push the optional keys out of reach."""
        text = (
            "result: failure\n\n=== Full log ===\n"
            "TASK [a : b] ***\n"
            "##### dns-views: FAILED one: x\n"
            "##### diagnose: testhost: one DoH request from the default source\n"
            "##### diagnose: < HTTP/2 502\n"
            "##### diagnose:  http2_module (shared)\n"
            "module-check: packages: httpd\n"
        )
        summary = ci_log_to_json.convert(text, "o.log")["summary"]
        self.assertEqual(
            list(summary)[:6],
            [
                "failed",
                "failed_tasks",
                "doh_diagnostics",
                "module_checks",
                "apache_modules",
                "failures",
            ],
        )


class TreeTest(unittest.TestCase):
    """The conversion of a directory."""

    def test_convert_tree(self):
        """Text logs become JSON; logs with a JSON file are left alone."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.log").write_text(SAMPLE, encoding="utf-8")
            (root / "b.log").write_text("x: y\n", encoding="utf-8")
            (root / "b.json").write_text("{}\n", encoding="utf-8")
            done = ci_log_to_json.convert_tree(root)
            self.assertEqual([path.name for path in done], ["a.json"])
            self.assertFalse((root / "a.log").exists())
            self.assertTrue((root / "b.log").exists())
            loaded = json.loads((root / "a.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded["source"], "a.log")

    def test_keep_text(self):
        """--keep-text keeps the text file."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "a.log").write_text(SAMPLE, encoding="utf-8")
            code = ci_log_to_json.main([str(root), "--keep-text"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "a.log").exists())
            self.assertTrue((root / "a.json").exists())


if __name__ == "__main__":
    unittest.main()
