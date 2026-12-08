# VPN, DNS and network administration

[Index](../TODO.md) · [Role status](role.md)

## VPN routing status update

2026-12-08, `b3045a8a`: the non-blocking `vpn-routing` CI job was pushed; no CI result has been checked and the existing VPN routing item remains in progress. This supersedes the fixed route lists described in the role status: generated internet routes now exclude both private ranges and `wireguard_endpoint_ips` so the tunnel endpoint stays reachable outside the tunnel. Set that variable to the actual public endpoint addresses if the server is behind NAT.

The job renders the role templates and is designed to check two peers reaching each other and the server over IPv4 and IPv6, IPv4 egress through NAT to a simulated internet host, direct client LAN access, endpoint reachability outside the tunnel, and removal of the forwarding rules. UDP echo on port 53 checks transport only, not DNS resolution. IPv6 internet egress and firewalld are not covered. Review the first CI run before marking routing verified.

## Owner follow-ups

- [ ] Add `<owner>.dyndns.<domain>` for every user in addition to the existing `<device>.<owner>.dyndns.<domain>` names. Decide which address the owner name tracks when a user has several devices and how updates and removals are handled.
- [ ] Evaluate LDAP authentication for PowerAdmin and integrate it if supported; verify that intended LDAP users can sign in and unauthorized users cannot.
- [ ] Let the main admin update every DNS record through PowerAdmin, across all managed zones. Verify record-edit permissions separately from LDAP sign-in and without granting ordinary users the same access.
- [ ] On changes to clients or domains, have Ansible reconcile all affected access restrictions, including Apache `Require forward-dns` rules and any other restrictions derived from those inventories. Check additions, renames and removals so obsolete grants do not linger; verify an unchanged rerun is idempotent.
- [ ] Enable mutual LAN reachability between the VPN server and participating clients, and between client LANs, where feasible. Preserve direct access to each node's own LAN; define which subnets are advertised and how overlapping subnets and return routes are handled.
- [ ] Evaluate an existing open-source GUI for WireGuard maintenance against the project's use cases, including owner/device mapping, DNS integration, LAN routing and Ansible-managed state. If one fits, deploy it using the same Apache virtual-host configuration and access policy as the other admin sites. Define which system owns peer configuration so GUI edits and Ansible runs do not overwrite each other.
