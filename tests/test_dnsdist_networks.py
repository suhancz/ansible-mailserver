"""Tests of the networks that DNSDist treats as internal.

DNSDist sends the sources of dnsdist_internal_networks to the recursor; every
other source is public and reaches only the authoritative server. The default
list holds the local and private ranges, so the internet is public. In the
container test the network of the test is a private range that the test leaves
out of the list: the resolver of the validators of Boulder (172.30.0.3) is a
public source and reaches only the authoritative server, like the resolver of
Let's Encrypt (tests/extra_vars.yml).

The tests read the files; nothing runs. Run: python3 -m unittest discover -s
tests -v (PyYAML is needed).
"""

import ipaddress
import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTTPD = ROOT / "templates/httpd"
INCLUDE = "IncludeOptional /etc/httpd/snippets/dns-over-https.inc"


def load(relative):
    """The YAML of a file of the repository."""
    path = ROOT / relative
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def covers(networks, address):
    """True when one of the networks holds the address."""
    ip = ipaddress.ip_address(address)
    return any(ip in ipaddress.ip_network(net) for net in networks)


def vhost_text(name):
    """The template of the HTTPS vhost with this name."""
    return (HTTPD / f"{name}-le-ssl.conf.j2").read_text(encoding="utf-8")


class DnsdistNetworksTest(unittest.TestCase):
    """The default list, the list of the container test and the template."""

    def test_the_default_list_is_the_private_ranges(self):
        """Private and local sources are internal, the internet is not."""
        networks = load("defaults/main.yml")["dnsdist_internal_networks"]
        for address in (
            "127.0.0.1",
            "10.1.2.3",
            "172.30.0.2",
            "192.168.1.1",
            "169.254.1.1",
            "::1",
            "fd00::1",
            "fe80::1",
        ):
            self.assertTrue(covers(networks, address), address)
        for address in ("8.8.8.8", "198.51.100.7", "2001:db8::7", "2606:4700::1"):
            self.assertFalse(covers(networks, address), address)

    def test_the_resolver_of_boulder_is_public_in_the_container_test(self):
        """The validators ask a resolver that DNSDist sees as the Internet.

        Boulder looks up the CAA records of every name up to the TLD (org,
        net), which the authoritative server refuses. So its validators ask a
        resolver of their own (tests/boulder-resolver) that answers the TLD
        itself and asks the role for the zones of the test, as the resolver of
        Let's Encrypt does. The list of the container test leaves out the
        network of the test, so that resolver and Boulder are public sources,
        and keeps the loopback and the LAN of the views test internal.
        """
        text = (ROOT / "tests/container_deploy.sh").read_text(encoding="utf-8")
        boulder = re.search(r"^boulder_ip=(\S+)", text, re.MULTILINE).group(1)
        resolver = re.search(r"^resolver_ip=(\S+)", text, re.MULTILINE).group(1)
        networks = load("tests/extra_vars.yml")["dnsdist_internal_networks"]
        self.assertFalse(covers(networks, resolver), resolver)
        self.assertFalse(covers(networks, boulder), boulder)
        for address in ("127.0.0.1", "10.99.0.7", "::1", "fd99::7"):
            self.assertTrue(covers(networks, address), address)
        for address in ("198.51.100.7", "2001:db8::7"):
            self.assertFalse(covers(networks, address), address)
        action = (ROOT / ".github/actions/boulder/action.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn(f"resolver_ip={resolver}", action)

    def test_the_template_has_no_fixed_list(self):
        """The template reads the variable and has no list of its own."""
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        self.assertIn("dnsdist_internal_networks", text)
        self.assertNotIn("172.16.0.0/12", text)

    def test_regex_rules_are_posix_expressions(self):
        """An inline flag like (?i) stops DNSDist from starting.

        RegexRule reads a POSIX extended expression, matches without regard to
        case and sees the query name without its final dot.
        """
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        patterns = re.findall(r"RegexRule\('([^']*)'\)", text)
        self.assertTrue(patterns)
        for pattern in patterns:
            self.assertNotIn("(?", pattern)
        challenge = re.compile(patterns[0])
        self.assertTrue(challenge.search("_acme-challenge.vpn.example.test"))
        self.assertTrue(challenge.search("_acme-challenge.host.vpn.example.test"))
        self.assertFalse(challenge.search("host._acme-challenge.vpn.example.test"))
        self.assertFalse(challenge.search("x_acme-challenge.vpn.example.test"))

    def test_dns_over_https_is_on_by_default_and_guarded(self):
        """A real server serves DoH, in the block that the switch guards.

        The temporary listener of DNSDist (before the certificate exists) is a
        switch of its own and off by default: Let's Encrypt asks on port 53.
        """
        defaults = load("defaults/main.yml")
        self.assertTrue(defaults["dns_over_https"])
        self.assertFalse(defaults["dns_over_https_before_certificate"])
        self.assertNotEqual(defaults["dnsdist_doh_port"], 443)
        self.assertEqual(defaults["dns_over_https_path"], "/dns-query")
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        start = text.index("{% if dns_over_https | default(false) | bool %}")
        end = text.index("{% endif %}\n\nsetACL")
        self.assertIn("addDOHLocal(", text[start:end])
        self.assertEqual(text.count("addDOHLocal("), 2)
        self.assertEqual(text[start:end].count("addDOHLocal("), 2)

    def test_dnsdist_answers_doh_itself_only_until_apache_is_there(self):
        """Port 443 of DNSDist exists only while the certificate does not.

        Apache binds port 443 later, so the listener is only in the block of
        the early fact, which is false once the certificate of the server
        exists, and the role switches it off before Apache starts.
        """
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        start = text.index("{% if dns_over_https_temporary | default(false) | bool %}")
        block = text[start : text.index("{% endif %}", start)]
        self.assertIn(":443'", block)
        self.assertIn("dns_over_https_temporary_certificate", block)
        self.assertNotIn("trustForwardedForHeader", block)
        tasks = (ROOT / "tasks/dnsdist.yml").read_text(encoding="utf-8")
        self.assertIn("not (dnsdist_doh_switched | default(false) | bool)", tasks)
        self.assertNotIn("letsencrypt", tasks)
        switch = (ROOT / "tasks/dnsdist_doh_switch.yml").read_text(encoding="utf-8")
        self.assertLess(
            switch.index("dnsdist_doh_switched: true"),
            switch.index("include_tasks: dnsdist.yml"),
        )
        self.assertIn("dns_over_https_before_certificate | default(false)", tasks)
        self.assertIn('creates: "{{ dns_over_https_temporary_key }}"', tasks)
        main = (ROOT / "tasks/main.yml").read_text(encoding="utf-8")
        self.assertLess(
            main.index("import_tasks: ssl.yml"),
            main.index("import_tasks: dnsdist_doh_switch.yml"),
        )
        self.assertLess(
            main.index("import_tasks: dnsdist_doh_switch.yml"),
            main.index("import_tasks: httpd.yml"),
        )

    def test_dns_over_https_is_behind_apache_on_the_loopback(self):
        """DNSDist listens on 127.0.0.1 without TLS and trusts the header.

        A listener that anyone could reach would let the client choose its own
        source address through X-Forwarded-For, so the listener is on the
        loopback and Apache sets the header from the address of the client.
        """
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        listener = re.search(r"^addDOHLocal\((.*)\)$", text, re.MULTILINE).group(1)
        self.assertTrue(listener.startswith("'127.0.0.1:"), listener)
        self.assertIn("nil, nil", listener)
        self.assertIn("trustForwardedForHeader=true", listener)
        snippet = (ROOT / "templates/httpd/dns-over-https.inc.j2").read_text(
            encoding="utf-8"
        )
        self.assertIn("<Location {{ dns_over_https_path }}>", snippet)
        self.assertIn("ProxyAddHeaders Off", snippet)
        self.assertIn("RequestHeader set X-Forwarded-For expr=%{REMOTE_ADDR}", snippet)
        self.assertIn("ProxyPass h2c://127.0.0.1:{{ dnsdist_doh_port }}", snippet)

    def test_dnsdist_never_takes_port_443_from_apache(self):
        """The DoH snippet of Apache decides; the switch follows the Apache tasks.

        A run of the DNS tasks alone must not clash with Apache, and must keep
        the listener of DNSDist where there is no Apache (the recursor mode).
        """
        tasks = (ROOT / "tasks/dnsdist.yml").read_text(encoding="utf-8")
        httpd = (ROOT / "tasks/httpd.yml").read_text(encoding="utf-8")
        snippet = "/etc/httpd/snippets/dns-over-https.inc"
        self.assertIn(f"dest: {snippet}", httpd)
        self.assertIn(f"path: {snippet}", tasks)
        self.assertIn("not dnsdist_doh_apache_snippet.stat.exists", tasks)
        main = (ROOT / "tasks/main.yml").read_text(encoding="utf-8")
        start = main.index("name: Hand port 443 from DNSDist to Apache")
        block = main[start : main.index("- name:", start + 1)]
        for tag in ("dns", "httpd"):
            self.assertIn(f"- {tag}\n", block)

    def test_the_catch_all_vhost_does_not_take_the_doh_name(self):
        """The redirect of every other name stays out of the DoH vhost.

        The wildcard vhost redirects whatever name no other vhost claims. It
        has no ServerName or ServerAlias of its own (they are commented out),
        and the DoH vhost names its host, so Apache gives the name to the DoH
        vhost whatever the order of the files.
        """
        catch_all = (ROOT / "templates/httpd/wildcard-le-ssl.conf.j2").read_text(
            encoding="utf-8"
        )
        for line in catch_all.splitlines():
            with self.subTest(line=line):
                self.assertFalse(
                    re.match(r"\s*Server(Name|Alias)\b", line),
                    "the catch-all names a host",
                )
        self.assertIn("RewriteRule ^ ", catch_all)
        sub = (ROOT / "templates/httpd/dns-over-https-le-ssl.conf.j2").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("RewriteRule ^ ", sub)
        self.assertIn("RewriteRule ^/$ {{ dns_over_https_path }} [PT,L]", sub)
        self.assertRegex(sub, r"(?m)^\s*ServerName ")

    def test_the_doh_snippet_is_a_file_of_its_own_for_two_vhosts(self):
        """The subdomain has a vhost, the other vhosts only include the file.

        The snippet is in a directory that Apache does not read by itself, so it
        serves only the vhosts that include it.
        """
        main = (ROOT / "templates/httpd/domain-le-ssl.conf.j2").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("ProxyPass", main)
        self.assertIn("IncludeOptional /etc/httpd/snippets/dns-over-https.inc", main)
        self.assertNotIn("dns_over_https_on_main_domain", main)
        sub = (ROOT / "templates/httpd/dns-over-https-le-ssl.conf.j2").read_text(
            encoding="utf-8"
        )
        self.assertIn("ServerName {{ dns_over_https_subdomain }}.", sub)
        self.assertIn("Include /etc/httpd/snippets/dns-over-https.inc", sub)
        defaults = load("defaults/main.yml")
        self.assertEqual(defaults["dns_over_https_subdomain"], "doh")
        self.assertTrue(defaults["dns_over_https_on_main_domain"])
        self.assertIn("custom_domains", sub)
        self.assertIn("ServerAlias", sub)
        tasks = (ROOT / "tasks/httpd.yml").read_text(encoding="utf-8")
        self.assertIn("dest: /etc/httpd/snippets/dns-over-https.inc", tasks)
        self.assertIn("(dns_over_https_subdomain | length > 0)", tasks)

    def test_vpn_clients_get_the_recursor_and_the_others_the_public_names(self):
        """The rules of port 53 decide for DoH too, by the address of the peer.

        Apache sets the address of the peer as the source (X-Forwarded-For), a
        client of the VPN has an address in the VPN pools, which are internal,
        so it gets the recursor and the VPN names; every other source gets the
        authoritative server, and the VPN names are refused to it.
        """
        text = (ROOT / "templates/dnsdist/dnsdist.conf.j2").read_text(encoding="utf-8")
        self.assertIn("wireguard.ipv4_pool, wireguard.ipv6_pool", text)
        listener = text.index("addDOHLocal('127.0.0.1:")
        rules = text.index("addAction(")
        self.assertLess(listener, rules)
        self.assertIn(
            "addAction(AndRule({NotRule(NetmaskGroupRule(internal_nets)), "
            "SuffixMatchNodeRule(vpn_names)}), RCodeAction(DNSRCode.REFUSED))",
            text,
        )
        self.assertIn(
            "addAction(NetmaskGroupRule(internal_nets), PoolAction('recursor'))", text
        )
        self.assertIn("addAction(AllRule(), PoolAction('auth'))", text)
        snippet = (ROOT / "templates/httpd/dns-over-https.inc.j2").read_text(
            encoding="utf-8"
        )
        self.assertIn("expr=%{REMOTE_ADDR}", snippet)


class DohEveryVhostTest(unittest.TestCase):
    """DoH answers on every HTTPS vhost, and nothing redirects its path."""

    def test_every_vhost_includes_the_snippet(self):
        """Always, with no condition: the file decides whether DoH is on."""
        paths = sorted(HTTPD.glob("*-le-ssl.conf.j2"))
        self.assertGreaterEqual(len(paths), 10)
        for path in paths:
            text = path.read_text(encoding="utf-8")
            with self.subTest(vhost=path.name):
                self.assertIn("/etc/httpd/snippets/dns-over-https.inc", text)
                if path.name.startswith("dns-over-https-"):
                    continue
                self.assertIn(INCLUDE, text)
                self.assertNotIn("dns_over_https", text)

    def test_the_catch_all_rules_come_after_the_include(self):
        """The snippet takes the path out of the rules that follow it."""
        for name in ("wildcard", "dyndns", "clientip"):
            text = vhost_text(name)
            with self.subTest(vhost=name):
                self.assertLess(text.index(INCLUDE), text.index("RewriteRule "))

    def test_the_vhosts_with_a_location_include_after_it(self):
        """The Require of the snippet has to be the one that counts."""
        for name in ("webdav", "vpn"):
            text = vhost_text(name)
            with self.subTest(vhost=name):
                self.assertLess(text.index("<Location />"), text.index(INCLUDE))

    def test_the_snippet_exempts_the_path_and_grants_access(self):
        """No redirect for the path, and no login of a vhost either."""
        snippet = (HTTPD / "dns-over-https.inc.j2").read_text(encoding="utf-8")
        self.assertIn("RewriteRule ^{{ dns_over_https_path }}$ - [END]", snippet)
        self.assertIn("Require all granted", snippet)

    def test_the_doh_tasks_run_with_the_dns_tag(self):
        """--tags dns configures DoH, and only where the vhosts of the role are.

        The recursor and acme modes of the container test run the dns tag
        without Apache vhosts, and Apache must not start there.
        """
        tasks = {task["name"]: task for task in load("tasks/httpd.yml")}
        check = tasks["Check that the Apache vhosts of the role are there"]
        self.assertEqual(check["tags"], "dns")
        for name in (
            "Create the directory of the Apache snippets",
            "Render the DNS over HTTPS snippet",
            "Render the vhost of the DNS over HTTPS subdomain",
        ):
            with self.subTest(task=name):
                self.assertEqual(tasks[name]["tags"], "dns")
                self.assertIn("doh_apache_vhosts.stat.exists", tasks[name]["when"])
        vhost_off = "Remove the vhost of the DoH subdomain when DNS over HTTPS is off"
        snippet_off = "Remove the DNS over HTTPS snippet when DNS over HTTPS is off"
        for name in (vhost_off, snippet_off):
            with self.subTest(task=name):
                self.assertEqual(tasks[name]["tags"], "dns")
        order = list(tasks)
        self.assertLess(order.index(vhost_off), order.index(snippet_off))


if __name__ == "__main__":
    unittest.main()
