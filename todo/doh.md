# DNS over HTTPS

[Index](../TODO.md)

Owner rules: pushes to `feature/*` only, never to `main`.

- [ ] in progress: DoH from the LAN source timed out on TCP connect (build
      51791093028, branch `feature/boulder-2.8.3`, PR #80). The firewall unit
      `ftp_passive` dropped all TCP to ports 40000-50000, which probably also
      dropped the SYN-ACK of outgoing connections with a source port in that
      range. `3527663f72` drops only `ct state new` (test in `tests/test_ftp.py`);
      the full build of the merge `37918070fc` passes (run 51798281160, job result
      only, the log was not read). Closes when the DoH checks pass in a few more
      full builds, or when a test opens connections from source ports in the
      range. The fast probes (`tests/lan_source_443_container.sh`, `0c68d6266f`)
      pass but do not use that range.
- [x] `shfmt` on `tests/lan_source_443_container.sh`: the connector has no
      shfmt check; both `Lint Code Base` runs on `37918070fc` (51798281288 and 51798275271) are green (job result, the log was not read). The 141 unit
      tests pass locally on the head commit, among them `test_lan_source_443.py`.
- [ ] in progress: check the syntax of `ftp_passive.nft` with `nft -c`. The
      connector cannot run `nft`, so none of it has run. Written: the template task
      in `tasks/ftp.yml` has a `validate:` that runs `nft -c -f -` on the file
      without the line that names the cgroup (that cgroup exists only while
      vsftpd runs), and the job `nft-ftp-passive` in `tests.yml`
      (`tests/nft_ftp_passive_container.sh`) checks the whole file with a cgroup
      that it creates, and a broken copy as a control. Closes when the job is
      green and the full build still passes with the `validate:`. Open risks: the
      cgroup of the runner may not be writable or in the cgroup v2 tree that nft
      reads (the job would fail at the setup, not at the syntax), the level 1 for
      a path of one component is not confirmed, and `nft -c` needs the netlink
      right in the container of the full build.
- [ ] in progress: rate limiting for DoH (asked by the owner, 2026-12-24;
      limit 10 requests per second per client, the excess is blocked, VPN and
      dyndns sources exempt; dynamic updates and the vhost forward lookups
      asked 2026-12-25). Done in DNSDist, not on the Apache side (the owner
      chose it): `dns_over_https_rate_limit` (default 10, 0 switches it off) in
      `templates/dnsdist/dnsdist.conf.j2`, DoH only, port 53 is not limited.
      `dyndns-sync` (`templates/dyndns/dyndns-sync.sh.j2`) reads the dyndns
      zones with `pdnsutil` and writes the exempt addresses and the two Apache
      includes with the `Require forward-dns` lines (PowerAdmin: every dyndns
      zone; PostfixAdmin: the zones of the admin). Unit tests pass locally
      (`tests/test_doh_rate_limit.py`, `tests/test_dyndns_sync.py`, 169 in all);
      nothing has run on a server or in CI. Closes when the full build passes
      with it. Open: the output format of `pdnsutil list-zone` that the script
      parses is not confirmed; no test runs the script with a fake `pdnsutil`;
      the limit is not tried with real traffic; the sources of the views test
      (LAN `10.99.0.7`, outside `198.51.100.7`) send few queries, so the limit
      should not touch them.
      Options read for the Apache side (2026-12-24, none tried, kept for the
      record):
  - `mod_ratelimit` is part of httpd but limits the bandwidth of a response,
    not the number of requests; it does not help.
  - `mod_qos` (EPEL 8, version 11.74) limits connections and request events per
    client address and per location; it is the realistic choice. Its
    documentation says to use request-level controls only with HTTP/2, and a
    DoH client sends many queries over one connection, so a cap on connections
    alone limits little.
  - `mod_evasive` counts requests per address; it is reported not to work as
    expected with the event MPM, which this server uses.
  - DNSDist has `MaxQPSIPRule` per source address, and Apache already passes
    the client address in `X-Forwarded-For`. That is not the Apache side, so it
    is only an alternative.
    Plan: install `mod_qos` (the package lists are in `files/dnf/`); put the
    limits for `{{ dns_over_https_path }}` into
    `templates/httpd/dns-over-https.inc.j2`, so that every vhost has them; keep
    the sources of the views test (LAN `10.99.0.7`, outside `198.51.100.7`) out
    of the limit or give them a high one in the test variables; add a unit test
    to `DohEveryVhostTest` in `tests/test_dnsdist_networks.py`; the full build
    proves that the DoH checks still pass. The module must not be loaded on a
    server that serves no DoH (the snippet decides).
