"""Tests of the setup of the ACME tests: the names, Boulder and the DNS address.

The jobs that run tests/container_deploy.sh get their certificates from Boulder.
Boulder refuses names under a TLD that is not public and under example
domains, so the container tests use real-looking names. The upgrade test
deploys the latest 2.x release first, which also uses Boulder, and applies the
new role with the variables of that machine (tests/upgrade/extra_vars.yml).
The tests read the files; nothing runs. Run: python3 -m unittest
discover -s tests -v (PyYAML is needed).
"""

import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC_TLDS = ("org", "net", "com", "info", "biz")
DEPLOY_WORKFLOWS = (
    "full-build.yml",
    "tests-acme.yml",
    "tests-container.yml",
    "tests-pdns-recursor.yml",
)


def load(relative):
    """The YAML of a file of the repository."""
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


def read(relative):
    """The text of a file of the repository."""
    return (ROOT / relative).read_text(encoding="utf-8")


def domains_of(variables):
    """The mail domain and the custom domains of a variable file."""
    return [variables["mailserver_domain"]] + variables["custom_domains"]


class ContainerTestNamesTest(unittest.TestCase):
    """Boulder issues for the names of the container tests."""

    def test_the_domains_end_in_a_public_tld(self):
        """A name under test or another unknown TLD is refused by Boulder."""
        for domain in domains_of(load("tests/extra_vars.yml")):
            with self.subTest(domain=domain):
                self.assertIn(domain.split(".")[-1], PUBLIC_TLDS)

    def test_no_domain_is_an_example_domain(self):
        """The linter of Boulder refuses names under an example domain."""
        for domain in domains_of(load("tests/extra_vars.yml")):
            with self.subTest(domain=domain):
                self.assertNotIn("example", domain.split("."))

    def test_the_aliases_use_domains_of_the_test(self):
        """An alias outside the domains of the test would have no zone."""
        variables = load("tests/extra_vars.yml")
        known = set(domains_of(variables))
        for user in variables["users"]:
            for alias in user.get("aliases", []):
                with self.subTest(alias=alias):
                    self.assertIn(alias.split("@")[1], known)


class UpgradeTestNamesTest(unittest.TestCase):
    """The upgrade test applies the new role to the machine of the 2.x role."""

    def test_the_upgrade_variables_keep_the_domain_of_the_2x_machine(self):
        """The latest 2.x release is deployed with the names of its Boulder test.

        The upgrade variables are those of the 2.x machine, so the domains end
        in a public TLD, as Boulder wants, and are not example domains.
        """
        variables = load("tests/upgrade/extra_vars.yml")
        for domain in domains_of(variables):
            with self.subTest(domain=domain):
                self.assertIn(domain.split(".")[-1], PUBLIC_TLDS)
                self.assertNotIn("example", domain.split("."))
        self.assertTrue(variables["dns_over_https_before_certificate"])

    def test_the_workflow_applies_the_upgrade_variables(self):
        """The new role gets the upgrade variables of the 2.x machine."""
        text = read(".github/workflows/upgrade-test.yml")
        self.assertIn("tests/upgrade/extra_vars.yml testhost:", text)
        self.assertNotIn("cp tests/extra_vars.yml", text)

    def test_both_jobs_use_boulder_and_not_pebble(self):
        """The baseline and the upgrade job start Boulder with the DNS of the host."""
        script = read("tests/container_deploy.sh")
        host_ip = re.search(r"^host_ip=(\S+)", script, re.MULTILINE).group(1)
        text = read(".github/workflows/upgrade-test.yml")
        self.assertEqual(text.count("uses: ./.github/actions/boulder"), 2)
        self.assertNotIn("doh-upstream", text)
        action = read(".github/actions/boulder/action.yml")
        self.assertIn(f'default: "{host_ip}:53"', action)
        self.assertNotIn("pebble", text.lower())
        self.assertIn("https://boulder:4431/directory", text)
        self.assertIn("/etc/boulder.minica.pem", text)

    def test_the_restore_starts_the_same_boulder_as_the_deployment(self):
        """The saved container gets the network, resolver and CA of start_boulder."""
        script = read("tests/container_deploy.sh")
        restore = read("tests/upgrade/baseline_image.sh")
        self.assertNotIn("pebble", restore.lower())
        for variable in (
            "acme_subnet",
            "acme_ipv6_subnet",
            "boulder_ip",
            "resolver_ip",
            "host_ip",
            "host_ipv6",
            "boulder_ca",
        ):
            with self.subTest(variable=variable):
                pattern = rf"^{variable}=(\S+)"
                self.assertEqual(
                    re.search(pattern, restore, re.MULTILINE).group(1),
                    re.search(pattern, script, re.MULTILINE).group(1),
                )
        for text in (
            'docker network connect --ip "${boulder_ip}" --alias boulder',
            "docker run -d --name boulder-resolver",
            "doh-early/cert.pem",
            "doh-early/key.pem",
            '--add-host "boulder:${boulder_ip}"',
        ):
            with self.subTest(text=text):
                self.assertIn(text, restore)


class BoulderWiringTest(unittest.TestCase):
    """The jobs start Boulder and point its validators at the test container."""

    def test_every_deploy_job_starts_boulder_with_the_dns_of_the_container(self):
        """The default of doh-upstream is the host of the test container.

        The jobs pass no input, so the one address is in the action.
        """
        script = read("tests/container_deploy.sh")
        host_ip = re.search(r"^host_ip=(\S+)", script, re.MULTILINE).group(1)
        action = load(".github/actions/boulder/action.yml")
        self.assertEqual(action["inputs"]["doh-upstream"]["default"], f"{host_ip}:53")
        for name in DEPLOY_WORKFLOWS:
            with self.subTest(workflow=name):
                text = read(f".github/workflows/{name}")
                self.assertIn("uses: ./.github/actions/boulder", text)
                self.assertNotIn("doh-upstream", text)

    def test_the_deploy_jobs_do_not_start_pebble(self):
        """Pebble is gone from the jobs that run the deployment script."""
        for name in DEPLOY_WORKFLOWS:
            with self.subTest(workflow=name):
                self.assertNotIn("pebble", read(f".github/workflows/{name}").lower())
        self.assertNotIn(
            "docker run -d --name pebble", read("tests/container_deploy.sh")
        )

    def test_only_the_boulder_job_publishes_the_images(self):
        """Only the Boulder job publishes the images of Boulder.

        The deploy jobs may hold packages: write, which the registry cache of
        the image build (build-image) needs for the push runs, but they do not
        publish the images of Boulder.
        """
        for name in DEPLOY_WORKFLOWS:
            with self.subTest(workflow=name):
                text = read(f".github/workflows/{name}")
                self.assertNotIn('publish: "true"', text)
        self.assertIn('publish: "true"', read(".github/workflows/tests-boulder.yml"))

    def test_the_directory_of_boulder_is_not_passed_through_the_env_file(self):
        """A write to GITHUB_ENV is a finding of zizmor; the path is fixed."""
        for relative in (
            ".github/actions/boulder/action.yml",
            ".github/workflows/tests-boulder.yml",
            "tests/container_deploy.sh",
        ):
            with self.subTest(file=relative):
                text = read(relative)
                self.assertNotIn("GITHUB_ENV", text)
                self.assertNotIn("${BOULDER_DIR:", text)

    def test_no_dns_proxy_stands_between_the_validators_and_dnsdist(self):
        """No dnsproxy container stands in front of the validators; they ask the resolver."""
        for relative in (
            ".github/actions/boulder/action.yml",
            "tests/container_deploy.sh",
        ):
            with self.subTest(file=relative):
                text = read(relative)
                self.assertNotIn("dnsproxy", text.replace("No DNS proxy", ""))
                self.assertNotIn("docker run -d --name boulder-doh", text)

    def test_the_diagnosis_lines_carry_their_topic(self):
        """The log is split by topic, so every line of the diagnosis has one."""
        text = read("tests/container_deploy.sh")
        for topic in ("dns", "boulder", "host"):
            with self.subTest(topic=topic):
                self.assertIn(f'topic = "{topic}"', text)
        self.assertNotIn("sed 's/^/##### acme: /'", text)

    def test_the_static_resolver_goes_under_the_key_of_each_boulder_config(self):
        """va.json has the key va, remoteva-*.json has rva (checked in Boulder).

        A resolver written under va into a remote validator adds a key that
        Boulder refuses, and the validator keeps asking Consul.
        """
        action = read(".github/actions/boulder/action.yml")
        self.assertIn('if has("va") then .va |= fix', action)
        self.assertIn('elif has("rva") then .rva |= fix', action)
        self.assertIn('error("no va or rva in the configuration")', action)
        self.assertNotIn("'.va |= (del(.dnsProvider)", action)

    def test_a_failed_start_of_boulder_reaches_the_published_log(self):
        """The jobs do not set JOB_LOG, so the start was written to /dev/null.

        The test script never ran when the start failed, and the report held
        only 'No such container: testhost'. The output of the start has a file
        of its own now, and a failed start adds its end to result/full.log.
        """
        action = read(".github/actions/boulder/action.yml")
        self.assertNotIn("JOB_LOG:-/dev/null", action)
        self.assertIn("${JOB_LOG:-${RUNNER_TEMP}/boulder-start.log}", action)
        self.assertIn("if: ${{ failure() }}", action)
        self.assertIn("##### boulder: ", action)
        self.assertIn("${GITHUB_WORKSPACE}/result/full.log", action)

    def test_every_way_of_dns_is_tested_from_the_vpn_and_from_outside(self):
        """UDP, TCP and DoH run the same views, and DoH on every name.

        The views ask from a source that is internal (the VPN pools are) and
        from a public one. The recursor mode covers UDP, TCP and the DoH of
        DNSDist itself; the deployment covers the DoH of Apache at the path on
        the mail domain, the custom domains and the host name, and at the
        subdomain of each domain.
        """
        script = read("tests/container_deploy.sh")
        for call in (
            'check_views_over udp "${lan_source}" "${outside_source}" "${host_ip}"',
            'check_views_over tcp "${lan_source}" "${outside_source}" "${host_ip}"',
            'check_views_over doh 10.99.0.7 198.51.100.7 "${host_ip}"',
            'check_views_over tcp fd99::7 2001:db8::7 "${host_ipv6}"',
        ):
            with self.subTest(call=call):
                self.assertIn(call, script)
        self.assertIn("check_doh_views\necho 'DNS over HTTPS answers", script)
        self.assertNotIn('"doh.${domain_name}|/"', script)
        self.assertIn('doh_url="https://${doh_name}/dns-query"', script)
        self.assertIn('doh_url="https://${host}/dns-query"', script)
        self.assertIn("docker cp tests/doh_query.py", script)
        self.assertTrue((ROOT / "tests/doh_query.py").is_file())

    def test_the_challenge_records_are_watched_in_the_test_container(self):
        """The watcher asks pdns only, and its file is part of the diagnosis."""
        script = read("tests/watch_challenge_txt.sh")
        self.assertIn("-p 5300", script)
        self.assertNotIn("5301", script)
        self.assertNotIn(":53 ", script)
        text = read("tests/container_deploy.sh")
        self.assertIn("watch-challenge-txt", text)
        self.assertIn("/var/log/challenge-txt.log", text)
        self.assertIn("_acme-challenge.dyndns.${domain}", text)

    def test_boulder_trusts_the_self_signed_certificate_of_the_doh(self):
        """The certificate joins the CA file of Boulder before it starts."""
        action = read(".github/actions/boulder/action.yml")
        bsetup = action.index("docker compose run --rm bsetup")
        start = action.index("docker compose run -d --name boulder-run")
        trust = action.index(">> test/certs/ipki/minica.pem")
        resolvers = action.index("dnsStaticResolvers = [$server]")
        self.assertLess(bsetup, trust)
        self.assertLess(trust, start)
        self.assertLess(resolvers, start)
        self.assertIn('"${resolver_ip}:443"', action)
        self.assertNotIn('"${doh_host}:443"', action)

    def test_the_container_gets_the_certificate_that_boulder_trusts(self):
        """The files of the job are the ones that the variables of the test name."""
        variables = load("tests/extra_vars.yml")
        script = read("tests/container_deploy.sh")
        self.assertTrue(variables["dns_over_https"])
        self.assertTrue(variables["dns_over_https_before_certificate"])
        for variable, source in (
            ("dns_over_https_temporary_certificate", "doh-early/cert.pem"),
            ("dns_over_https_temporary_key", "doh-early/key.pem"),
        ):
            with self.subTest(variable=variable):
                self.assertIn(f'{source}" "${{name}}:{variables[variable]}"', script)


BOULDER_STEP = """\
      - name: Start Boulder, the ACME test server
        timeout-minutes: 45
        uses: ./.github/actions/boulder
"""


class BoulderStartTest(unittest.TestCase):
    """Every job starts Boulder with the same step, right after the checkout."""

    workflows = DEPLOY_WORKFLOWS + ("upgrade-test.yml",)

    def test_every_start_is_the_same_step(self):
        """A start with other inputs, limits or comments is a deviation."""
        for name in self.workflows:
            text = read(f".github/workflows/{name}")
            with self.subTest(workflow=name):
                starts = text.count("uses: ./.github/actions/boulder")
                self.assertGreaterEqual(starts, 1)
                self.assertEqual(text.count(BOULDER_STEP), starts)

    def test_the_deploy_jobs_start_boulder_before_anything_is_built(self):
        """The step comes right after the checkout, before a build or a setup."""
        checkout = (
            "      - name: Check out the repository\n"
            "        uses: actions/checkout@main\n"
            "        with:\n"
            "          persist-credentials: false\n"
        )
        for name in DEPLOY_WORKFLOWS:
            text = read(f".github/workflows/{name}")
            with self.subTest(workflow=name):
                self.assertEqual(
                    text.count(checkout + BOULDER_STEP),
                    text.count(BOULDER_STEP),
                )


if __name__ == "__main__":
    unittest.main()
