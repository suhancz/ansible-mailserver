"""Filters for the routes of the VPN clients (see defaults/main.yml)."""

import ipaddress


def _networks(values):
    return [ipaddress.ip_network(str(value), strict=False) for value in values]


def exclude_networks(whole, excluded):
    """Return the prefixes that cover whole without excluded.

    whole and excluded are lists of CIDR strings; IPv4 and IPv6 may be mixed,
    each family is handled apart. The result is a sorted list of strings with
    adjacent prefixes merged.
    """
    result = _networks(whole)
    for cut in _networks(excluded):
        remaining = []
        for net in result:
            if net.version != cut.version or not net.overlaps(cut):
                remaining.append(net)
            elif net.prefixlen < cut.prefixlen:
                remaining.extend(net.address_exclude(cut))
            # otherwise cut covers net completely and net is dropped
        result = remaining
    merged = []
    for version in (4, 6):
        merged.extend(
            ipaddress.collapse_addresses([n for n in result if n.version == version])
        )
    return [str(net) for net in merged]


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {"exclude_networks": exclude_networks}
