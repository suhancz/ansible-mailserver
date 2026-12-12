"""Parse saved WireGuard interface and peer sections."""

import re

_SECTION = re.compile(r"(?m)^[ \t]*\[([^\]\r\n]+)\][ \t]*(?:[#;][^\n]*)?\r?$")
_FIELD = re.compile(r"(?m)^[ \t]*([A-Za-z][A-Za-z0-9]*)[ \t]*=[ \t]*([^\r\n#]*)")
_OWNER = re.compile(r"(?m)^[ \t]*#[ \t]*(\S+)[ \t]+owned by[ \t]+(\S+)[ \t]*\r?$")


def parse_wireguard_config(text):
    """Return interface settings and peers without altering the inventory."""
    sections = list(_SECTION.finditer(text))
    result = {"interface": {}, "peers": []}
    for index, section in enumerate(sections):
        end = sections[index + 1].start() if index + 1 < len(sections) else len(text)
        body = text[section.end() : end]
        fields = {key: value.strip() for key, value in _FIELD.findall(body)}
        name = section.group(1).strip().lower()
        if name == "interface":
            result["interface"].update(fields)
        elif name == "peer":
            owner = _OWNER.search(body)
            if owner:
                fields.update(name=owner.group(1), owner=owner.group(2))
            result["peers"].append(fields)
    return result


class FilterModule:  # pylint: disable=too-few-public-methods
    """Expose the WireGuard parser to Ansible."""

    def filters(self):
        """Return the supported filters."""
        return {"parse_wireguard_config": parse_wireguard_config}
