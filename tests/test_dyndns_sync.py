"""dyndns-sync: the forward-dns names of the vhosts and the DoH sources."""

import pathlib
import subprocess
import unittest

import yaml

try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(relative):
    """Return the text of a file of the role."""
    return (ROOT / relative).read_text(encoding="utf-8")


class DyndnsSyncScriptTest(unittest.TestCase):
    """The script reads PowerDNS and writes the includes and the address list."""

    def setUp(self):
        self.script = read("templates/dyndns/dyndns-sync.sh.j2")

    def test_it_reads_the_zones_with_pdnsutil(self):
        """The zones come from pdnsutil, limited to the dyndns names."""
        self.assertIn("pdnsutil list-all-zones", self.script)
        self.assertIn('pdnsutil list-zone "$zone"', self.script)
        self.assertIn("dyndns\\.${domain_re}", self.script)

    def test_the_admin_include_has_the_two_zones_of_the_admin(self):
        """Other users zones are not in the file that PostfixAdmin includes."""
        self.assertIn('-v a="dyndns.$domain"', self.script)
        self.assertIn('-v b="$admin.dyndns.$domain"', self.script)
        self.assertIn("($1 == a || $1 == b)", self.script)
        self.assertIn('"$tmp/records" | sort -u >"$tmp/names-admin"', self.script)

    def test_the_other_include_has_every_zone(self):
        """The file of PowerAdmin has no zone filter."""
        line = next(line for line in self.script.splitlines() if "names-all" in line)
        self.assertNotIn("$1 ==", line)
        self.assertIn("$2 != $1", line)
        self.assertIn("$2 ~ /^[a-z0-9._-]+$/", line)

    def test_only_plain_names_and_no_apex_are_written_to_the_includes(self):
        """The files are Apache configuration: a name is checked before use."""
        for name in ("names-admin", "names-all"):
            line = next(
                line
                for line in self.script.splitlines()
                if line.endswith(f'>"$tmp/{name}"')
            )
            with self.subTest(name=name):
                self.assertIn("$2 != $1", line)
                self.assertIn("$2 ~ /^[a-z0-9._-]+$/", line)
                self.assertIn('print "Require forward-dns " $2', line)

    def test_the_addresses_are_checked_before_they_are_written(self):
        """Only text that looks like an address reaches the list of DNSDist."""
        self.assertIn("$3 ~ /^[0-9a-fA-F:.]+$/", self.script)

    def test_every_zone_feeds_the_doh_addresses(self):
        """The address list is built from the records of all dyndns zones."""
        records = self.script.index('>>"$tmp/records"')
        addresses = self.script.index('>"$tmp/addresses"')
        self.assertLess(records, addresses)
        self.assertIn(
            'exempt_doh="{{ dyndns_exempt_doh | bool | lower }}"', self.script
        )
        self.assertIn('if [ "$exempt_doh" = true ]; then', self.script)

    def test_the_template_has_no_jinja_tag_lines(self):
        """shellcheck and shfmt read the template as shell: only quoted values."""
        for number, line in enumerate(self.script.splitlines(), 1):
            if line.startswith("#"):
                continue
            with self.subTest(line=number):
                self.assertNotIn("{%", line)
                if "{{" in line:
                    self.assertRegex(line, r'^[a-z_]+="\{\{ [a-z_| ]+ \}\}"$')

    def test_the_doh_switch_follows_the_rate_limit(self):
        """The addresses are written when the rate limit of DoH is on."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertIn(
            "dns_over_https_rate_limit | int > 0", defaults["dyndns_exempt_doh"]
        )

    def test_a_failed_read_keeps_the_old_files(self):
        """Nothing is replaced before every pdnsutil call worked."""
        first_write = self.script.index('replace "$tmp/')
        for message in (
            "pdnsutil list-all-zones failed, keeping the old files",
            "no dyndns zone found, keeping the old files",
            "pdnsutil list-zone $zone failed, keeping the old files",
        ):
            with self.subTest(message=message):
                self.assertLess(self.script.index(message), first_write)

    def test_both_includes_are_replaced_before_one_test_and_one_reload(self):
        """Both files change, then one configtest decides and one reload follows."""
        admin = self.script.index('replace "$tmp/include-admin"')
        every = self.script.index('replace "$tmp/include-all"')
        test = self.script.index('httpd -t 2>"$tmp/configtest"')
        rollback = self.script.index('cp -p "$tmp/old.$(basename "$f")" "$f"')
        reload = self.script.index("systemctl reload httpd")
        self.assertLess(admin, every)
        self.assertLess(every, test)
        self.assertLess(test, rollback)
        self.assertLess(rollback, reload)
        self.assertEqual(self.script.count("systemctl reload httpd"), 1)
        self.assertIn("systemctl is-active --quiet httpd", self.script)

    def test_both_old_files_are_kept_for_the_rollback(self):
        """The old content is saved before the first file is replaced."""
        saved = self.script.index('cp -p "$f" "$tmp/old.$(basename "$f")"')
        self.assertLess(saved, self.script.index('replace "$tmp/include-admin"'))
        self.assertIn('for f in "$include_admin" "$include_all"', self.script)

    def test_a_new_include_that_fails_the_test_is_removed(self):
        """A file that did not exist before is removed, not left broken."""
        self.assertIn('rm -f "$f"', self.script)

    def test_a_file_is_replaced_only_when_it_changed(self):
        """An unchanged file is left alone, so Apache is not reloaded for it."""
        self.assertIn('cmp -s "$new" "$dest"', self.script)

    def test_the_address_list_is_readable_by_dnsdist_only(self):
        """The list belongs to root and its group is dnsdist."""
        self.assertIn(
            'replace "$tmp/addresses" "$list" root:dnsdist u=rw,g=r,o=', self.script
        )

    def test_one_run_at_a_time(self):
        """A lock keeps two runs apart, and a wait lets a burst of updates end."""
        self.assertIn("flock -w 60 9", self.script)
        self.assertIn('sleep "${1:-5}"', self.script)


@unittest.skipIf(jinja2 is None, "Jinja2 is not installed")
class DyndnsSyncRenderTest(unittest.TestCase):
    """The template renders to a script that bash reads."""

    def render(self, exempt):
        """Render the template with the defaults of the role and one switch."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        env = jinja2.Environment(undefined=jinja2.StrictUndefined)
        env.filters["bool"] = lambda value: str(value).lower() in ("true", "yes", "1")
        variables = {
            "mailserver_domain": "example.org",
            "mailserver_admin_user": "sha",
            "dyndns_forward_dns_file": defaults["dyndns_forward_dns_file"],
            "dyndns_forward_dns_all_file": defaults["dyndns_forward_dns_all_file"],
            "dyndns_addresses_file": defaults["dyndns_addresses_file"],
            "dyndns_exempt_doh": exempt,
        }
        template = env.from_string(read("templates/dyndns/dyndns-sync.sh.j2"))
        return template.render(**variables)

    def test_every_tag_is_replaced_and_bash_reads_the_script(self):
        """No Jinja text is left, and bash -n finds no syntax error."""
        for exempt in (True, False):
            text = self.render(exempt)
            with self.subTest(exempt=exempt):
                self.assertNotIn("{{", text)
                self.assertNotIn("{%", text)
                result = subprocess.run(
                    ["bash", "-n"],
                    input=text,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_assignments_have_the_values_of_the_role(self):
        """The paths and names are in quotes, and the DoH switch follows."""
        text = self.render(True)
        self.assertIn('domain="example.org"', text)
        self.assertIn('admin="sha"', text)
        self.assertIn(
            'include_admin="/etc/httpd/snippets/dyndns-forward-dns.inc"', text
        )
        self.assertIn('list="/etc/dnsdist/dyndns-addresses.list"', text)
        self.assertIn('exempt_doh="true"', text)
        self.assertIn('exempt_doh="false"', self.render(False))


class DyndnsSyncContainerCheckTest(unittest.TestCase):
    """The full build reads what dyndns-sync wrote, as the task cannot fail."""

    def setUp(self):
        self.deploy = read("tests/container_deploy.sh")
        self.check = read("tests/dyndns_sync_check.sh")

    def test_the_check_runs_after_the_doh_checks_of_the_full_mode(self):
        """A record added to a zone must not disturb the checks of DoH."""
        start = self.deploy.index("check_services\ncheck_doh_views\n")
        call = self.deploy.index("check_dyndns_sync\n", start)
        self.assertLess(start, call)
        self.assertLess(call, self.deploy.index("report_kolab_web\ndocker exec"))

    def test_the_paths_come_from_the_defaults(self):
        """The check reads the three file names from defaults/main.yml."""
        for variable in (
            "dyndns_forward_dns_file",
            "dyndns_forward_dns_all_file",
            "dyndns_addresses_file",
        ):
            with self.subTest(variable=variable):
                self.assertIn(f"s/^{variable}: *//p", self.deploy)

    def test_the_script_is_valid_bash_and_copied_into_the_container(self):
        """bash -n reads it, and the check copies and runs the same file."""
        result = subprocess.run(
            ["bash", "-n", str(ROOT / "tests/dyndns_sync_check.sh")],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("docker cp tests/dyndns_sync_check.sh", self.deploy)
        self.assertIn("/usr/local/bin/dyndns-sync-check", self.deploy)

    def test_the_script_checks_what_the_service_wrote(self):
        """Result, header lines, mode of the list, and one added record."""
        for text in (
            "show -p Result --value dyndns-sync.service",
            "# Managed by dyndns-sync",
            "'dnsdist 640'",
            "replace-rrset",
            "Require forward-dns ${record}",
            "192.0.2.77",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.check)


class DyndnsSyncVhostsTest(unittest.TestCase):
    """The vhosts take the forward-dns names from the includes."""

    # template: (variable, number of RequireAny blocks in the source). The
    # two Directory blocks of PowerAdmin call one macro, so the source has one.
    VHOSTS = {
        "kolab-webadmin-restrict.conf.j2": ("httpd_access_admin_file", 1),
        "cyrus-le-ssl.conf.j2": ("httpd_access_admin_file", 1),
        "poweradmin-le-ssl.conf.j2": ("httpd_access_all_file", 1),
    }

    def test_both_require_blocks_include_the_file_of_the_vhost(self):
        """PowerAdmin takes every zone, the Kolab web admin the admin zones."""
        for vhost, (variable, blocks) in self.VHOSTS.items():
            text = read(f"templates/httpd/{vhost}")
            with self.subTest(vhost=vhost):
                self.assertEqual(text.count("Include {{ " + variable + " }}"), blocks)
                self.assertNotIn("dyndns_forward_dns", text)
                self.assertNotIn("Require ip", text)
                self.assertEqual(text.count("<RequireAny>"), blocks)
                self.assertNotIn("wg_configs", text)

    def test_the_include_is_inside_the_require_blocks(self):
        """A name that does not match leaves the VPN pools, not everybody."""
        for vhost in self.VHOSTS:
            text = read(f"templates/httpd/{vhost}")
            with self.subTest(vhost=vhost):
                start = text.index("<RequireAny>")
                end = text.index("</RequireAny>")
                block = text[start:end]
                self.assertIn("Include {{ httpd_access_", block)

    def test_the_access_includes_have_the_pools_and_the_dyndns_lines(self):
        """One template makes both includes: the VPN pools and the sync file."""
        text = read("templates/httpd/access.inc.j2")
        self.assertIn(
            "Require ip {{ wireguard.ipv4_pool }} {{ wireguard.ipv6_pool }}", text
        )
        self.assertIn("IncludeOptional {{ item.dyndns_file }}", text)
        self.assertNotIn("Require forward-dns", text)

    def test_the_tasks_render_both_includes_before_the_vhosts(self):
        """The includes exist when Apache reads the vhosts, and name the files."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertEqual(
            defaults["httpd_access_admin_file"],
            "/etc/httpd/snippets/access-admin.inc",
        )
        self.assertEqual(
            defaults["httpd_access_all_file"], "/etc/httpd/snippets/access-all.inc"
        )
        tasks = yaml.safe_load(read("tasks/httpd/access_includes.yml"))
        names = [task["name"] for task in tasks]
        render = tasks[names.index("Render the access includes of the admin pages")]
        self.assertEqual(
            render["loop"],
            [
                {
                    "dest": "{{ httpd_access_admin_file }}",
                    "dyndns_file": "{{ dyndns_forward_dns_file }}",
                },
                {
                    "dest": "{{ httpd_access_all_file }}",
                    "dyndns_file": "{{ dyndns_forward_dns_all_file }}",
                },
            ],
        )
        self.assertEqual(render["notify"], "Restart httpd")
        kolab = read("tasks/kolab/main.yml")
        self.assertLess(
            kolab.index("import_tasks: httpd/access_includes.yml"),
            kolab.index("src: httpd/cyrus-le-ssl.conf.j2"),
        )
        # certificate-reload reloads Apache before tasks/httpd/main.yml runs,
        # and the vhost of Cyrus includes the certificate snippet
        self.assertLess(
            kolab.index("import_tasks: httpd/snippets.yml"),
            kolab.index("src: httpd/cyrus-le-ssl.conf.j2"),
        )
        wireguard = {
            task["name"]: task
            for task in yaml.safe_load(read("tasks/wireguard/main.yml"))
        }
        self.assertNotIn("Render the access includes of the admin pages", wireguard)
        for vhosts in (
            "Safeguard Kolab web admin interface",
            "Render PowerAdmin web config templates",
        ):
            with self.subTest(vhosts=vhosts):
                self.assertTrue(set(wireguard[vhosts]["tags"]) <= set(render["tags"]))

    def test_no_template_has_a_fixed_forward_dns_line(self):
        """The lines come from dyndns-sync only."""
        users = sorted(
            path.name
            for path in (ROOT / "templates/httpd").glob("*")
            if "Require forward-dns" in path.read_text(encoding="utf-8")
        )
        self.assertEqual(users, [])

    def test_the_files_are_named_in_the_defaults(self):
        """The three files have their paths in the defaults."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertEqual(
            defaults["dyndns_forward_dns_file"],
            "/etc/httpd/snippets/dyndns-forward-dns.inc",
        )
        self.assertEqual(
            defaults["dyndns_forward_dns_all_file"],
            "/etc/httpd/snippets/dyndns-forward-dns-all.inc",
        )
        self.assertEqual(
            defaults["dyndns_addresses_file"], "/etc/dnsdist/dyndns-addresses.list"
        )

    def test_the_files_share_the_directory_that_the_task_creates(self):
        """One directory task covers both Apache includes."""
        defaults = yaml.safe_load(read("defaults/main.yml"))
        self.assertEqual(
            pathlib.PurePosixPath(defaults["dyndns_forward_dns_file"]).parent,
            pathlib.PurePosixPath(defaults["dyndns_forward_dns_all_file"]).parent,
        )


class DyndnsSyncUnitsTest(unittest.TestCase):
    """A dyndns update runs the script, and the role installs everything."""

    def test_the_path_unit_watches_the_log_of_the_dyndns_vhost(self):
        """The path unit starts the service when the access log changes."""
        path = read("templates/systemd/dyndns-sync.path.j2")
        vhost = read("templates/httpd/dyndns-le-ssl.conf.j2")
        log = "/var/log/httpd/dyndns_access.log"
        self.assertIn(f"PathModified={log}", path)
        self.assertIn(log, vhost)
        self.assertIn("Unit=dyndns-sync.service", path)

    def test_the_service_runs_the_installed_script_without_a_start_limit(self):
        """A burst of updates must not hit the start limit of systemd."""
        service = read("templates/systemd/dyndns-sync.service.j2")
        self.assertIn("ExecStart=/usr/local/sbin/dyndns-sync", service)
        self.assertIn("StartLimitIntervalSec=0", service)
        self.assertIn("Type=oneshot", service)

    def test_the_tasks_install_and_start_everything_for_public_dns(self):
        """The tasks need public_dns and install, watch and run the script."""
        tasks = {
            task["name"]: task for task in yaml.safe_load(read("tasks/dns/dyndns.yml"))
        }
        names = (
            "Create the directory of the Apache snippets for dyndns-sync",
            "Install the dyndns-sync script",
            "Install the units that run it when a dyndns update arrives",
            "Watch the dyndns updates",
            "Write the forward-dns names and the DoH sources from the dyndns zones",
        )
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(tasks[name]["when"], "public_dns | bool")
        script = tasks[names[1]]["ansible.builtin.template"]
        self.assertEqual(script["src"], "dyndns/dyndns-sync.sh.j2")
        self.assertEqual(script["dest"], "/usr/local/sbin/dyndns-sync")
        self.assertEqual(script["mode"], "u=rwx,go=rx")
        watch = tasks[names[3]]["ansible.builtin.systemd"]
        self.assertEqual(watch["name"], "dyndns-sync.path")
        self.assertTrue(watch["enabled"])
        self.assertFalse(tasks[names[4]]["failed_when"])


if __name__ == "__main__":
    unittest.main()
