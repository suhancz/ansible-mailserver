# DNS over HTTPS

[Index](../TODO.md)

Owner rules: pushes to `feature/*` only, never to `main`.

- [ ] to do: rate limiting for DoH on the Apache side (asked by the owner,
      2026-12-24). Start only when the DoH checks of the full build pass (the
      vhost change of `87f34b14b` and the request diagnostics that follow it), so
      that a limit cannot hide a failure of the test.
      Options (read 2026-12-24, none tried):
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
