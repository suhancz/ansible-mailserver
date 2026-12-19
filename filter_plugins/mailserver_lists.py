"""Filters that build small lists and maps for the tasks of the role."""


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
    tasks/define_vpn_clients.yml). The owner is the user.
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
            "mailserver_duplicates": mailserver_duplicates,
            "mailserver_vpn_clients": mailserver_vpn_clients,
        }
