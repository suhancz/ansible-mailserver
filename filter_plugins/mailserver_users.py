"""Filters for the user names of tasks/misc/normalize_users.yml."""

import re


def mailserver_raw_usernames(users, family_mode=False):
    """Return the name that each user's username is derived from.

    The explicit name if there is one; in family mode the first name;
    otherwise the first initial and the surname.
    """
    names = []
    for user in users:
        if "name" in user:
            names.append(user["name"])
        elif family_mode:
            names.append(user["firstname"])
        else:
            names.append(user["firstname"][:1] + user["surname"])
    return names


def mailserver_effective_users(users, converted):
    """Return the users with their effective names.

    converted holds the plain ASCII version of mailserver_raw_usernames, one
    for each user. The username is that text in lowercase without spaces and
    apostrophes; the name as the user gave it stays in name_input.
    """
    if len(users) != len(converted):
        raise ValueError(f"{len(converted)} converted names for {len(users)} users")
    return [
        {
            **user,
            "name": re.sub("[ ']", "", text.lower()),
            "name_input": user.get("name", ""),
        }
        for user, text in zip(users, converted)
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


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_raw_usernames": mailserver_raw_usernames,
            "mailserver_effective_users": mailserver_effective_users,
            "mailserver_duplicates": mailserver_duplicates,
        }
