"""Filters that build small lists and maps for the tasks of the role."""

import re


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


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_userhost_domains": mailserver_userhost_domains,
            "mailserver_installed_from": mailserver_installed_from,
            "mailserver_duplicates": mailserver_duplicates,
            "mailserver_vpn_clients": mailserver_vpn_clients,
        }
