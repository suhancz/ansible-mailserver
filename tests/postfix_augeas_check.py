"""Says whether Augeas can parse the Postfix files, and where it stops.

setup-kolab saves main.cf and master.cf through Augeas, and a file that does
not parse makes the save fail ("Unable to save to file!"). The CI jobs run this
script in the container with the python3 of setup-kolab, which has the module:

    docker exec -i testhost /usr/bin/python3 - < tests/postfix_augeas_check.py

It only reads. The fresh install and the upgrade of a 2.x machine can be
compared with its output.
"""

import augeas

FILES = (
    ("/etc/postfix/main.cf", "Postfix_Main.lns"),
    ("/etc/postfix/master.cf", "Postfix_Master.lns"),
)


def main():
    """Print the parse state of each Postfix file and the lines near an error."""
    aug = augeas.Augeas(flags=augeas.Augeas.NO_MODL_AUTOLOAD)
    for path, lens in FILES:
        aug.transform(lens, path)
    aug.load()
    for path, _lens in FILES:
        err = "/augeas/files" + path + "/error"
        state = aug.get(err)
        print(path, "parse:", state or "ok")
        if not state:
            continue
        line = int(aug.get(err + "/line") or 0)
        print(
            "  message:",
            aug.get(err + "/message"),
            "| line",
            line,
            "| char",
            aug.get(err + "/char"),
        )
        with open(path, "rb") as handle:
            rows = handle.read().split(b"\n")
        print("  lines in the file:", len(rows))
        for num in range(max(1, line - 5), min(len(rows), line + 3) + 1):
            print(f"  {num}: {rows[num - 1]!r}")


main()
