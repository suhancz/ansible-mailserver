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


class FilterModule:  # pylint: disable=too-few-public-methods
    """Ansible filter plugin."""

    def filters(self):
        """Return the filters of this plugin."""
        return {
            "mailserver_duplicates": mailserver_duplicates,
        }
