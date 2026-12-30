"""Render the templates of the role with its defaults and test data.

The CI jobs and the unit tests use it to get the text of a template without
deploying the role. Ansible is not needed: Jinja2 and PyYAML are enough, with
the few Ansible filters that the templates use. The files that the vhosts
name with Include are rendered from the task file that writes them
(tasks/httpd_snippets.yml), so the destinations and the names come from the
role and not from a copy of them here.

Usage: render_templates.py snippets|templates DEST_DIR [NAME.j2 ...]
  snippets   the Apache includes of tasks/httpd_snippets.yml, at their paths
             below DEST_DIR (a leading / of the path is dropped)
  templates  the named templates of templates/ (httpd/x.conf.j2), as
             DEST_DIR/NAME without the .j2
"""

import base64
import pathlib
import re
import shlex
import sys

import jinja2
import yaml
from jinja2.nativetypes import NativeEnvironment

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
TRUE = ("1", "true", "yes", "on")

TEST_VARS = {
    "mailserver_domain": "example.test",
    "mailserver_hostname": "mail",
    "mailserver_admin_user": "admin",
    "ldap_admin_password": "secret1",
    "custom_domains": ["one.test", "two.test"],
    "users": [
        {"name": "admin", "password": "secret1"},
        {"name": "bob", "password": "secret2"},
    ],
    "wg_configs": {
        "laptop": {"cidr": "10.8.0.2,fd00::2", "owner": "bob"},
    },
    "wg_server_ipv4": "10.8.0.1",
    "wg_server_ipv6": "fd00::1",
    "wg_client": "laptop",
    "dyndns_item": "laptop",
    "now": {"date": "2026-12-29", "time": "02:00:00"},
    "postfixadmin_setup_password": {"stdout": "1234:abcd"},
    "ansible_facts": {
        "default_ipv4": {"address": "192.0.2.10"},
        "default_ipv6": {"address": "2001:db8::10"},
    },
}


def _bool(value):
    """The bool filter of Ansible."""
    return value if isinstance(value, bool) else str(value).lower() in TRUE


def _setup(jinja):
    """Add the Ansible filters that the templates use."""
    jinja.filters.update(
        {
            "bool": _bool,
            "regex_replace": lambda v, pattern, text="": re.sub(pattern, text, v),
            "password_hash": lambda v, *args: "$2b$12$hash",
            "split": lambda v, sep=None: str(v).split(sep),
            "regex_escape": lambda v: re.escape(str(v)),
            "quote": lambda v: shlex.quote(str(v)),
            "b64encode": lambda v: base64.b64encode(str(v).encode()).decode(),
        }
    )
    return jinja


def environment(native=False):
    """Return the Jinja2 environment, reading the templates of the role."""
    kind = NativeEnvironment if native else jinja2.Environment
    return _setup(
        kind(
            loader=jinja2.FileSystemLoader(str(TEMPLATES)),
            keep_trailing_newline=True,
            trim_blocks=True,
        )
    )


def context(**extra):
    """Return the defaults of the role with the test data and extra values."""
    defaults = yaml.safe_load((ROOT / "defaults" / "main.yml").read_text("utf-8"))
    wireguard = dict(defaults.get("wireguard") or {})
    wireguard.update(ipv4_pool="10.8.0.0/24", ipv6_pool="fd00::/64")
    values = {**defaults, **TEST_VARS, "wireguard": wireguard, **extra}
    # tasks/dns/pdns.yml: pdns_config | combine(pdns_config_extra). Ansible
    # templates the values too, and the secrets are facts of tasks/main.yml.
    values.setdefault("powerdns_api_key", "testapikey")
    values.setdefault("powerdns_db_password", "testdbpassword")
    values.setdefault(
        "pdns_settings",
        evaluate(
            {
                **defaults.get("pdns_config", {}),
                **defaults.get("pdns_config_extra", {}),
            },
            values,
        ),
    )
    for key, value in defaults.items():
        if key in TEST_VARS or key in extra:
            continue
        if isinstance(value, str) and ("{{" in value or "{%" in value):
            try:
                values[key] = evaluate(value, values)
            except Exception:  # pylint: disable=broad-exception-caught
                pass  # it needs a fact or a variable that the test has not
    return values


def evaluate(value, variables):
    """Template a value of a task the way Ansible does (lists stay lists)."""
    if isinstance(value, str) and "{{" in value:
        return environment(native=True).from_string(value).render(**variables)
    if isinstance(value, list):
        return [evaluate(item, variables) for item in value]
    if isinstance(value, dict):
        return {key: evaluate(item, variables) for key, item in value.items()}
    return value


def render(name, variables=None, **extra):
    """Render a template of templates/ by its path below that folder."""
    values = {**(variables if variables is not None else context()), **extra}
    return environment().get_template(name).render(**values)


def snippets(variables=None):
    """Return {path: text} of the files that tasks/httpd/snippets.yml writes."""
    base = variables if variables is not None else context()
    tasks = yaml.safe_load(
        (ROOT / "tasks" / "httpd" / "snippets.yml").read_text("utf-8")
    )
    written = {}
    for task in tasks:
        template = task.get("ansible.builtin.template")
        if not template:
            continue
        for item in task.get("loop") or [None]:
            scope = {**base, "item": evaluate(item, base)}
            for key, value in (task.get("vars") or {}).items():
                scope[key] = evaluate(value, scope)
            written[evaluate(template["dest"], scope)] = render(
                evaluate(template["src"], scope), scope
            )
    return written


def main(argv):
    """Write the rendered files below a folder."""
    if len(argv) < 3 or argv[1] not in ("snippets", "templates"):
        sys.exit(__doc__)
    target = pathlib.Path(argv[2])
    if argv[1] == "snippets":
        files = {p.lstrip("/"): t for p, t in snippets().items()}
    else:
        files = {name[: -len(".j2")]: render(name) for name in argv[3:]}
    for name, text in files.items():
        out = target / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print("rendered", name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
