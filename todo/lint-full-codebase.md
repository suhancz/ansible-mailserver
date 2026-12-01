# Full-codebase lint follow-up

[Index](../TODO.md) · [Lint checklist](lint.md)

[Full-codebase run 46641725734](https://github.com/suhancz/ansible-mailserver/actions/runs/46641725734) on `25dffd2`: 213 worker runs, seven failed. The three target paths were present in worker commands; shared exit codes do not indicate findings on each input file.

- [ ] Codespell (65): `templates/amavisd/amavisd.conf.j2` reports `shs`, `optin`, `SAV`, `currupted`, and `sav`; the same findings appear under `tests/roles/ansible-mailserver/`. Start with the unambiguous `currupted` typo after checking its context; review the other tokens before editing or allowing them.
- [ ] Black (1): format `templates/dyndns/dynamic_dns_client.py.j2` without changing the rendered Python behavior.
- [ ] isort (1): put standard-library imports before `requests` in the same Python template.
- [ ] Pylint (28): address line length, docstrings, naming, import order, resolver callback arguments, and duplicate helpers in `tests/test_check_links.py` and `tests/test_split_lint_log.py`.
- [ ] ShellCheck (1): address quoting and Jinja-related diagnostics in `templates/dyndns/dynamic_dns_client.sh.j2`; the same command included both NAT templates but reported no findings in them.
- [ ] SQLFluff (2): configure the dialect for `files/mariadb/powerdnsdb_schema.sql` and rerun to see actual lint findings.
- [ ] ansible-lint (4): diagnose the lock wait and rerun; this run did not produce rule findings.
