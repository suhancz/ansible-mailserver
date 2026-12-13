"""Filters that work out the addresses and display names of the users.

They hold the logic of tasks/misc/generate_addresses.yml (see there for the
rules): the names that have to be converted to plain Latin ASCII, the
addresses and display names of every user, and the addresses that belong to
two users.
"""

import re


def _words(text, separators):
    """Split a text at the separator characters into its words."""
    return re.sub("[" + separators + "]+", " ", str(text)).split()


def _text(value):
    """Return a value as text; a missing or empty value is an empty text."""
    return "" if value is None else str(value)


def mailserver_address_inputs(users, default_surname="", mail_domains=None):
    """Return the names the addresses and display names are built from.

    Every first name and surname, each of their words, the default surname and
    the surnames of the mail domains, without empty texts and repetitions.
    """
    found = []
    for user in users:
        for key in ("firstname", "surname"):
            text = _text(user.get(key))
            found.append(text)
            found.extend(_words(text, "._ -"))
    found.append(_text(default_surname))
    for domain in mail_domains or []:
        found.append(_text(domain.get("surname")))
    return list(dict.fromkeys(text for text in found if text))


def _generated(user, names, mail_domains, first, last):
    """Return the addresses that the mail domains give to the user."""
    generated = []
    for domain in mail_domains:
        if "surname" in domain:
            domain_surname = names.get(domain["surname"], "")
            if domain_surname == "" or domain_surname != last:
                continue
        style = domain.get("style", "givenname.surname")
        if style == "username":
            generated.append(user["name"] + "@" + domain["name"])
        elif style == "givenname" and first:
            generated.append(first + "@" + domain["name"])
        elif style == "givenname.surname" and first and last:
            generated.append(first + "." + last + "@" + domain["name"])
    return generated


def _display_names(addresses, official_words, official_name, nickname):
    """Return the display name of every address of a user."""
    result = {}
    for address in addresses:
        local = address.split("@")[0]
        words = _words(local, "._+-")
        official = any(
            word != "" and (word in words or (len(word) >= 3 and word in local))
            for word in official_words
        )
        result[address] = official_name if official else nickname
    return result


def _user_display_names(user, names, addresses):
    """Return the display name of every address of a user (see the rules in
    tasks/misc/generate_addresses.yml)."""
    official_words = [
        names.get(word, "")
        for key in ("firstname", "surname")
        for word in _words(_text(user.get(key)), "._ -")
    ]
    official_name = ""
    if "firstname" in user:
        official_name = user["firstname"]
        if "surname" in user:
            official_name = f"{official_name} {user['surname']}"
    nickname = (
        user.get("display_name")
        or user.get("name_input")
        or official_name
        or user["name"]
    )
    return _display_names(addresses, official_words, official_name, nickname)


def mailserver_addresses(
    users, names, mailserver_domain, default_surname="", mail_domains=None
):
    """Return the users with their addresses and display names added.

    names maps the first names, surnames and their words to plain Latin ASCII
    (the result of files/misc/ascii_name.py). Every user gets primary_address,
    generated_aliases, all_addresses, address_display_names and display_name.
    """
    mail_domains = mail_domains or []
    result = []
    for user in users:
        first = names.get(user["firstname"], "") if "firstname" in user else ""
        last = names.get(user.get("surname", default_surname), "")
        primary = str(
            user.get("primary_address", user["name"] + "@" + mailserver_domain)
        ).lower()
        generated = _generated(user, names, mail_domains, first, last)
        every = list(
            dict.fromkeys(
                str(address).lower()
                for address in [primary] + generated + list(user.get("aliases", []))
            )
        )
        display = _user_display_names(user, names, every)
        result.append(
            {
                **user,
                "primary_address": primary,
                "generated_aliases": generated,
                "all_addresses": every,
                "address_display_names": display,
                "display_name": display[primary],
            }
        )
    return result


def mailserver_address_conflicts(users):
    """Return the addresses that belong to more than one user."""
    owner = {}
    clashes = []
    for user in users:
        for address in user["all_addresses"]:
            if address in owner and owner[address] != user["name"]:
                clashes.append(f"{address} ({owner[address]}, {user['name']})")
            else:
                owner[address] = user["name"]
    return clashes


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_address_inputs": mailserver_address_inputs,
            "mailserver_addresses": mailserver_addresses,
            "mailserver_address_conflicts": mailserver_address_conflicts,
        }
