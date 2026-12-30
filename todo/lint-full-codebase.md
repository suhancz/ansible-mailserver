# Full-codebase lint follow-up

[Index](../TODO.md) · [Lint checklist](lint.md)

[Full-codebase run 46641725734](https://github.com/suhancz/ansible-mailserver/actions/runs/46641725734) on `25dffd2`: 213 worker runs, seven failed. The three target paths were present in worker commands; shared exit codes do not indicate findings on each input file.

- [ ] Codespell (65): `templates/amavisd/amavisd.conf.j2` reports five findings (the words are in the log of the run), and the same findings appear under `tests/roles/ansible-mailserver/`. Start with the unambiguous typo after checking its context; review the other tokens before editing or allowing them.
- [ ] in progress: Black (1): `templates/dyndns/dynamic_dns_client.py.j2` no longer exists (`tasks/dns/dyndns.yml` downloads `addons/dynamic_dns_client.py` from PowerAdmin at `dyndns_client_ref`). Black on the whole repository (2026-12-30, local, 78 files) found one file to reformat: `tests/test_spamassassin_rules.py` (a call that Black wraps over three lines); fixed. The item closes when the Black check of a CI run passes on the head.
- [ ] in progress: isort (1): the same file is gone. isort on `tests/` (2026-12-30, local) reports nothing. A run on the whole repository also reads the vendored `.ansible/collections` (community.crypto, community.dns), which is not part of the role: those findings are not ours. The item closes when the isort check of a CI run passes on the head.
- [ ] Pylint (28): address line length, docstrings, naming, import order, resolver callback arguments, and duplicate helpers in `tests/test_check_links.py` and `tests/test_split_lint_log.py`.
- [ ] in progress: ShellCheck (1): address quoting and Jinja-related diagnostics in `templates/dyndns/dynamic_dns_client.sh.j2`; the same command included both NAT templates but reported no findings in them. The Jinja tags stand in comments and end in `+%}`, the password is passed as base64, the URLs and credentials are quoted, and one inline `SC1083` disable stays at the hostname placeholder (no file-wide exception). The rendered files are linted by the quick test `rendered-lint` (`tests/rendered_lint.yml`); the item closes when a CI run of it passes for both renderings of the client. The IMAP environment file template is gone (the passwords are files now), so `dotenv-linter` is not used and needs no exception.
- [ ] SQLFluff (2): configure the dialect for `files/mariadb/powerdnsdb_schema.sql` and rerun to see actual lint findings.
- [ ] ansible-lint (4): diagnose the lock wait and rerun; this run did not produce rule findings.
