#!/usr/bin/env bash
# Render the Apache templates of templates/httpd with the defaults of the role
# and check them with httpd -t, the command that dyndns-sync runs before it
# reloads Apache. Run it in a container of the role's base image from the root
# of the repository; nothing of the role is deployed.
set -euo pipefail

dnf -y install epel-release >/dev/null
dnf -y install httpd mod_ssl mod_authnz_pam openssl python3.12 python3.12-pip \
	>/dev/null
python3.12 -m pip install --quiet jinja2 pyyaml

# The default vhost of mod_ssl names a certificate that exists only after the
# first start; the rendered vhosts bring their own.
rm -f /etc/httpd/conf.d/ssl.conf /etc/httpd/conf.d/welcome.conf
echo "Listen 443" >/etc/httpd/conf.d/listen-443.conf
# The module of the PAM login of the webdav and vpn vhosts, as tasks/webdav.yml
cp files/httpd/55-authnz_pam.conf /etc/httpd/conf.modules.d/55-authnz_pam.conf
mkdir -p /etc/letsencrypt/certificates /etc/httpd/snippets /var/run/apache2 \
	/var/www/poweradmin /var/www/postfixadmin/public /var/www/html/webdav \
	/var/www/html/.vpn
cp files/httpd/options-ssl-apache.conf /etc/letsencrypt/options-ssl-apache.conf
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=example.test \
	-keyout /etc/letsencrypt/certificates/example.test.key \
	-out /etc/letsencrypt/certificates/example.test.pem 2>/dev/null

python3.12 - <<'PY'
import pathlib
import re

import jinja2
import yaml

HTTPD = pathlib.Path("templates/httpd")
with open("defaults/main.yml", encoding="utf-8") as handle:
    defaults = yaml.safe_load(handle)
wireguard = dict(defaults.get("wireguard") or {})
wireguard.update(ipv4_pool="10.8.0.0/24", ipv6_pool="fd00::/64")
context = {
    **defaults,
    "mailserver_domain": "example.test",
    "mailserver_hostname": "mail",
    "mailserver_admin_user": "admin",
    "custom_domains": ["one.test", "two.test"],
    "wireguard": wireguard,
}
environment = jinja2.Environment(
    loader=jinja2.FileSystemLoader(str(HTTPD)),
    keep_trailing_newline=True,
    trim_blocks=True,
)
environment.filters["regex_replace"] = lambda value, pattern, text: re.sub(
    pattern, text, value
)


def write(template, destination, **extra):
    text = environment.get_template(template).render(**{**context, **extra})
    pathlib.Path(destination).write_text(text, encoding="utf-8")
    print(f"rendered {template} -> {destination}")


for path in sorted(HTTPD.glob("*.conf.j2")):
    write(path.name, f"/etc/httpd/conf.d/{path.name[:-3]}")
write(
    "access.inc.j2",
    defaults["httpd_access_admin_file"],
    item={"dyndns_file": defaults["dyndns_forward_dns_file"]},
)
write(
    "access.inc.j2",
    defaults["httpd_access_all_file"],
    item={"dyndns_file": defaults["dyndns_forward_dns_all_file"]},
)
write(
    "dns-over-https.inc.j2",
    "/etc/httpd/snippets/dns-over-https.inc",
    dns_over_https_path=context.get("dns_over_https_path", "/dns-query"),
    dnsdist_doh_port=context.get("dnsdist_doh_port", 8053),
)
PY

echo "##### rendered files"
ls /etc/httpd/conf.d /etc/httpd/snippets

httpd -t
echo "httpd -t: syntax ok"

# Control: a broken file must fail, or the check above proves nothing
echo "NoSuchDirective on" >/etc/httpd/conf.d/zz-broken.conf
if httpd -t 2>/dev/null; then
	echo "##### FAILED: httpd -t accepted a broken file"
	exit 1
fi
rm -f /etc/httpd/conf.d/zz-broken.conf
echo "control: a broken file is refused"
