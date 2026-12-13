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


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_userhost_domains": mailserver_userhost_domains,
            "mailserver_installed_from": mailserver_installed_from,
        }
