"""The DoH rate limit of DNSDist and the list of the sources it never limits."""

import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class DohRateLimitRuleTest(unittest.TestCase):
    """The rule is for DoH only and comes before every routing rule."""

    def setUp(self):
        self.text = read("templates/dnsdist/dnsdist.conf.j2")

    def test_the_rule_drops_the_excess_of_doh_queries_only(self):
        """Port 53 is not limited: the selector names the DoH protocol."""
        self.assertIn("IncomingProtocolRule('DoH')", self.text)
        self.assertIn("MaxQPSIPRule({{ dns_over_https_rate_limit | int }})", self.text)
        self.assertIn("DropAction())", self.text)

    def test_the_exempt_sources_are_checked_before_the_rate(self):
        """An exempt source is never counted: the rate comes last."""
        rule = self.text.index("IncomingProtocolRule('DoH')")
        line = self.text[rule : self.text.index("\n", rule)]
        self.assertLess(line.index("doh_unlimited)"), line.index("MaxQPSIPRule"))
        self.assertLess(line.index("doh_unlimited_dyn)"), line.index("MaxQPSIPRule"))

    def test_the_rule_comes_before_the_routing_rules(self):
        """The first matching action decides, so the limit has to be first."""
        rule = self.text.index("IncomingProtocolRule('DoH')")
        first_routing = self.text.index("addAction(AndRule({NotRule(NetmaskGroupRule")
        self.assertLess(rule, first_routing)

    def test_the_limit_is_on_by_default_and_can_be_switched_off(self):
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertEqual(defaults["dns_over_https_rate_limit"], 10)
        self.assertEqual(defaults["dns_over_https_unlimited_extra"], [])
        self.assertIn("dns_over_https_rate_limit | int > 0", self.text)

    def test_the_file_is_read_again_and_a_bad_line_is_skipped(self):
        self.assertIn("doh_unlimited_dyn:clear()", self.text)
        self.assertIn(
            "pcall(function() doh_unlimited_dyn:addMask(line) end)", self.text
        )
        self.assertIn("if file == nil then", self.text)


class DohUnlimitedUpdateTest(unittest.TestCase):
    """The script lists the names of the vhosts, and a dyndns update runs it."""

    def setUp(self):
        self.script = read("templates/dyndns/doh-unlimited-update.sh.j2")

    def test_the_names_are_those_of_the_forward_dns_vhosts(self):
        """Only these two vhosts use forward-dns, with the same two names."""
        for vhost in ("postfixadmin", "poweradmin"):
            text = read(f"templates/httpd/{vhost}-le-ssl.conf.j2")
            with self.subTest(vhost=vhost):
                self.assertIn(
                    "Require forward-dns {{ dynamic_host_name }}.dyndns."
                    "{{ mailserver_domain }}",
                    text,
                )
                self.assertIn(
                    "Require forward-dns {{ dynamic_host_name }}."
                    "{{ mailserver_admin_user }}.dyndns.{{ mailserver_domain }}",
                    text,
                )
        self.assertIn("client ~ '.dyndns.' ~ mailserver_domain", self.script)
        self.assertIn(
            "client ~ '.' ~ mailserver_admin_user ~ '.dyndns.' ~ mailserver_domain",
            self.script,
        )

    def test_no_other_vhost_uses_forward_dns(self):
        """A new use needs its names in the script."""
        users = sorted(
            path.name
            for path in (ROOT / "templates/httpd").glob("*")
            if "forward-dns" in path.read_text(encoding="utf-8")
        )
        self.assertEqual(
            users, ["postfixadmin-le-ssl.conf.j2", "poweradmin-le-ssl.conf.j2"]
        )

    def test_the_server_is_not_a_client(self):
        self.assertIn("if client != 'server'", self.script)

    def test_a_failed_lookup_keeps_the_old_list(self):
        """The file is replaced only after every lookup worked."""
        self.assertLess(
            self.script.index("keeping the old list"), self.script.index("mv -f")
        )
        self.assertIn("exit 1", self.script)

    def test_the_file_is_replaced_only_when_it_changed(self):
        self.assertIn('cmp -s "$tmp" "$list"', self.script)

    def test_the_list_is_readable_by_dnsdist_only(self):
        self.assertIn('chown root:dnsdist "$tmp"', self.script)
        self.assertIn('chmod u=rw,g=r,o= "$tmp"', self.script)

    def test_the_path_unit_watches_the_log_of_the_dyndns_vhost(self):
        """The dyndns vhost logs to the file that the path unit watches."""
        path = read("templates/systemd/doh-unlimited-update.path.j2")
        vhost = read("templates/httpd/dyndns-le-ssl.conf.j2")
        log = "/var/log/httpd/poweradmin_access.log"
        self.assertIn(f"PathModified={log}", path)
        self.assertIn(log, vhost)
        self.assertIn("Unit=doh-unlimited-update.service", path)

    def test_the_service_runs_the_installed_script_without_a_start_limit(self):
        service = read("templates/systemd/doh-unlimited-update.service.j2")
        self.assertIn("ExecStart=/usr/local/sbin/doh-unlimited-update", service)
        self.assertIn("StartLimitIntervalSec=0", service)
        self.assertIn("Type=oneshot", service)

    def test_the_tasks_install_and_start_everything_under_one_condition(self):
        tasks = {
            task["name"]: task for task in yaml.safe_load(read("tasks/dyndns.yml"))
        }
        names = (
            "Install the script that lists the dyndns addresses for the DoH limit",
            "Install the units that run it when a dyndns update arrives",
            "Watch the dyndns updates for the DoH limit",
            "Write the list of the dyndns addresses for the DoH limit",
        )
        conditions = {tasks[name]["when"] for name in names}
        self.assertEqual(len(conditions), 1)
        condition = conditions.pop()
        for part in ("public_dns", "dns_over_https", "dns_over_https_rate_limit"):
            self.assertIn(part, condition)
        script = tasks[names[0]]["ansible.builtin.template"]
        self.assertEqual(script["dest"], "/usr/local/sbin/doh-unlimited-update")
        self.assertEqual(script["mode"], "u=rwx,go=rx")
        watch = tasks[names[2]]["ansible.builtin.systemd"]
        self.assertEqual(watch["name"], "doh-unlimited-update.path")
        self.assertTrue(watch["enabled"])
        self.assertFalse(tasks[names[3]]["failed_when"])


if __name__ == "__main__":
    unittest.main()
