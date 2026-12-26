"""Filter that adapts the DynDNS client of PowerAdmin to this server.

The client is addons/dynamic_dns_client.py of PowerAdmin. The role downloads it
and this filter replaces the values of its DEFAULTS and its lookup address
(tasks/dns/dyndns.yml). The script itself stays the one of PowerAdmin.
"""

import json
import re

DEFAULTS = re.compile(r"^DEFAULTS = \{\n.*?^\}$", re.DOTALL | re.MULTILINE)
LOOKUP = re.compile(r"^ip_lookup_url = .*$", re.MULTILINE)
GENERIC_NAME = "socket.gethostname().split('.', 1)[0].lower() + "


def dyndns_client(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    upstream, login, password, url, lookup_url, hostname=None, generic_suffix=None
):
    """Return the client script of PowerAdmin with the values of this server.

    upstream is the text of the script. The DEFAULTS get login, password, url
    and the name to update: hostname is a fixed name; generic_suffix makes the
    script take the short name of the machine that runs it and add the suffix.
    The line of ip_lookup_url gets lookup_url. A script without the DEFAULTS or
    the line is refused, so that a changed layout of PowerAdmin is not missed.
    """
    if (hostname is None) == (generic_suffix is None):
        raise ValueError("give either hostname or generic_suffix")
    if hostname is not None:
        name = json.dumps(hostname)
    else:
        name = GENERIC_NAME + json.dumps(generic_suffix)
    values = {
        "login": json.dumps(login),
        "password": json.dumps(password),
        "dyndns": name,
        "url": json.dumps(url),
    }
    block = "DEFAULTS = {\n"
    block += "".join(
        f"    {json.dumps(key)}: {value},\n" for key, value in values.items()
    )
    block += "}"
    text, count = DEFAULTS.subn(lambda _: block, upstream)
    if count != 1:
        raise ValueError("the DEFAULTS of the DynDNS client are not in the script")
    line = "ip_lookup_url = " + json.dumps(lookup_url)
    text, count = LOOKUP.subn(lambda _: line, text)
    if count != 1:
        raise ValueError("the ip_lookup_url of the DynDNS client is not in the script")
    return text


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {"dyndns_client": dyndns_client}
