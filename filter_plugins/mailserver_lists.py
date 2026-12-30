"""Filters that build small lists and maps for the tasks of the role."""

import ipaddress
import re


def mailserver_ip_canonical(value):
    """Return an IP address in its shortest form, in lowercase.

    fd00:99:0:0:0:0:0:1, FD00:99::1 and fd00:99::1 are one address and give the
    same text, so that a check for repeated addresses sees them as equal. A text
    that is no IP address stays as it is, apart from the spaces around it.
    """
    text = str(value).strip()
    try:
        return ipaddress.ip_address(text).compressed
    except ValueError:
        return text


def mailserver_userhost_domains(mail_domains, main_domain):
    """Return the domains of the user web sites with their settings.

    The map has the main domain and every domain of mail_domains, in lowercase;
    the value of a family domain (one with a surname) is {"surname": ...}, the
    value of every other domain is empty (tasks/httpd/userhosts.yml).
    """
    domains = {main_domain.lower(): {}}
    for domain in mail_domains or []:
        domains[domain["name"].lower()] = (
            {"surname": domain["surname"]} if "surname" in domain else {}
        )
    return domains


def mailserver_installed_from(packages, candidates, release_pattern):
    """Return the candidates of which an installed copy has a matching release.

    packages is ansible_facts.packages (name to a list of installed copies with
    their release); release_pattern is a regular expression searched in each
    release. The order of the candidates stays.
    """
    return [
        name
        for name in candidates
        if name in packages
        and any(
            re.search(release_pattern, str(copy["release"])) for copy in packages[name]
        )
    ]


def mailserver_duplicates(values):
    """Return the values that occur more than once, each once, in order."""
    seen = set()
    duplicates = []
    for value in values:
        if value in seen:
            if value not in duplicates:
                duplicates.append(value)
        else:
            seen.add(value)
    return duplicates


def mailserver_vpn_clients(users):
    """Return the VPN clients of the users as dicts with name and owner.

    A user without a vpn list is one client, named after the user; a user with
    a vpn list has one client for each entry (the rule of
    tasks/wireguard/define_vpn_clients.yml). The owner is the user.
    """
    clients = []
    for user in users:
        entries = user["vpn"] if "vpn" in user else [{"name": user["name"]}]
        clients.extend(
            {"name": entry["name"], "owner": user["name"]} for entry in entries
        )
    return clients


def _numbers(values):
    """Return the whole numbers in a value or a list of values."""
    if values is None:
        return []
    if not isinstance(values, (list, tuple)):
        values = [values]
    numbers = []
    for value in values:
        try:
            numbers.append(int(value))
        except (TypeError, ValueError):
            continue
    return numbers


def mailserver_next_id(
    ldap_entries, local_passwd, local_groups, minimum=1000, maximum=60000
):
    """Return the next number for a new user and its group.

    The number is above every user and group number in the range that the
    directory entries (dicts with uidNumber and gidNumber), the local passwd
    table and the local group table (getent: name to a list of fields) use, so
    that the number of a deleted account is not used again; the first one is
    the minimum. The ranges are the ones of login.defs (UID_MIN and UID_MAX).
    """
    taken = []
    for entry in ldap_entries or []:
        taken += _numbers(entry.get("uidNumber")) + _numbers(entry.get("gidNumber"))
    for fields in (local_passwd or {}).values():
        taken += _numbers(fields[1:3]) if fields else []
    for fields in (local_groups or {}).values():
        taken += _numbers(fields[1:2]) if fields else []
    in_range = [number for number in taken if minimum <= number <= maximum]
    number = max(in_range) + 1 if in_range else minimum
    if number > maximum:
        raise ValueError(
            f"No free user number: every number from {minimum} to {maximum} "
            "is used or lies below one that is used"
        )
    return number


def mailserver_uid_owners(ldap_entries, local_passwd, number):
    """Return the names of the accounts that have the user number.

    ldap_entries are the directory entries (dicts with uid and uidNumber; the
    dn names an entry without a uid), local_passwd is the getent table of the
    local accounts (name to a list of fields). The names are sorted and each
    one is there once.
    """
    owners = set()
    for entry in ldap_entries or []:
        if number in _numbers(entry.get("uidNumber")):
            names = entry.get("uid") or entry.get("dn") or "?"
            owners.update(names if isinstance(names, list) else [names])
    for name, fields in (local_passwd or {}).items():
        if fields and number in _numbers(fields[1:2]):
            owners.add(name)
    return sorted(owners)


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_userhost_domains": mailserver_userhost_domains,
            "mailserver_installed_from": mailserver_installed_from,
            "mailserver_duplicates": mailserver_duplicates,
            "mailserver_ip_canonical": mailserver_ip_canonical,
            "mailserver_vpn_clients": mailserver_vpn_clients,
            "mailserver_next_id": mailserver_next_id,
            "mailserver_uid_owners": mailserver_uid_owners,
        }
