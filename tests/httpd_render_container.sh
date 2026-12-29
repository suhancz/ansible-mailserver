#!/usr/bin/env bash
# Render the Apache templates of templates/httpd with the defaults of the role
# (tests/render_templates.py) and check them with httpd -t, the command that
# dyndns-sync runs before it reloads Apache. The files that the vhosts name
# with Include are written the way tasks/httpd_snippets.yml writes them. Run it
# in a container of the role's base image from the root of the repository;
# nothing of the role is deployed.
set -euo pipefail

dnf -y install epel-release >/dev/null
dnf -y install httpd mod_ssl mod_ldap mod_authnz_pam openssl python3.12 \
	python3.12-pip >/dev/null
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
# The RewriteMap program of the user web sites: httpd -t needs the file, as
# tasks/httpd/userhosts.yml installs it
install -D -m 0755 files/httpd/userhost_map.py /usr/local/libexec/userhost_map.py
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=example.test \
	-keyout /etc/letsencrypt/certificates/example.test.key \
	-out /etc/letsencrypt/certificates/example.test.pem 2>/dev/null

python3.12 - <<'PY'
import pathlib
import sys

sys.path.insert(0, "tests")
import render_templates as rt  # noqa: E402  # pylint: disable=import-error

context = rt.context()


def write(destination, text):
    pathlib.Path(destination).write_text(text, encoding="utf-8")
    print(f"rendered -> {destination}")


for path in sorted((rt.TEMPLATES / "httpd").glob("*.conf.j2")):
    write(f"/etc/httpd/conf.d/{path.name[:-3]}", rt.render(f"httpd/{path.name}"))
for destination, text in rt.snippets(context).items():
    write(destination, text)
for name, key in (
    ("admin", "httpd_access_admin_file"),
    ("all", "httpd_access_all_file"),
):
    dyndns = context["dyndns_forward_dns_file" if name == "admin" else "dyndns_forward_dns_all_file"]
    write(
        context[key],
        rt.render("httpd/access.inc.j2", item={"dyndns_file": dyndns}),
    )
write("/etc/httpd/snippets/dns-over-https.inc", rt.render("httpd/dns-over-https.inc.j2"))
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

# Control: a vhost whose include is missing must fail too, so that the vhosts
# really read the files above
mv /etc/httpd/snippets/ssl-certificate.inc /etc/httpd/snippets/ssl.moved
if httpd -t 2>/dev/null; then
	echo "##### FAILED: httpd -t accepted vhosts without their include"
	exit 1
fi
mv /etc/httpd/snippets/ssl.moved /etc/httpd/snippets/ssl-certificate.inc
httpd -t
echo "control: a broken file and a missing include are refused"
