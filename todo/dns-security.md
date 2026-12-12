# DNS and security follow-up (2026-12-09)

[CI checklist](ci.md) · [Todo index](../TODO.md)

## Pushed, verification pending

- [x] `faf1241`: mark the read-only `wg pubkey` task unchanged.
- [x] `d8ca0a8`, `ec22a1c`: adjust DynDNS zone discovery, creation and kind changes; keep read-only tasks unchanged and guard zone-root AAAA creation.
- [x] `9481244`: restrict PowerAdmin config permissions, guard archive extraction, and make PowerDNS restarts conditional.
- [x] `2f910bf`: gate DKIM and ACME restarts on record changes, reuse WireGuard server addresses and replace matching hosts entries, and guard IPv6 settings in DynDNS and the NetworkManager fallback.

## Open

- [ ] Read lint and CI results on the branch head. Run two DNS converges: the second should not restart services for unchanged TXT records or add hosts entries. Verify a pool change, a compressed IPv6 pool, and the IPv4-only DynDNS and NetworkManager paths. Check for duplicate hosts entries left by older runs.
- [ ] Verify `pdnsutil list-all-zones` and its output with the deployed version, and confirm the PowerAdmin archive layout and permissions on existing config backups.
- [ ] Investigate PowerAdmin password-hash churn from random salts and per-record PowerDNS command overhead.
- [ ] Review the AIDE timer and the initialize/promote handlers before changing `aide.yml`. `aide -u` runs on deploy when a baseline exists; confirm how unexpected changes are reviewed before a new baseline is promoted. Preserve first-run initialization.
- [ ] Continue the remaining security task review.

No local test run or CI result was verified for these changes.
