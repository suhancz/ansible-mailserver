# VPN, DNS and network administration

[Index](../TODO.md) · [Role status](role.md)

## VPN routing status update

2026-12-08, `b3045a8a`: the non-blocking `vpn-routing` CI job was pushed. Status 2026-12-15: the VPN routing item was closed on 2026-12-13 on CI proof (run 49147650565 on `80039a9fa`, `vpn-routing` 0 checks failed, see [role](role.md)); firewalld, a DNS answer through the server and a run on a server are not shown. This supersedes the fixed route lists described in the role status: generated internet routes now exclude both private ranges and `wireguard_endpoint_ips` so the tunnel endpoint stays reachable outside the tunnel. Set that variable to the actual public endpoint addresses if the server is behind NAT.

The job renders the role templates and is designed to check two peers reaching each other and the server over IPv4 and IPv6, IPv4 egress through NAT to a simulated internet host, direct client LAN access, endpoint reachability outside the tunnel, and removal of the forwarding rules. UDP echo on port 53 checks transport only, not DNS resolution. IPv6 internet egress and firewalld are not covered. Review the first CI run before marking routing verified.

## Owner follow-ups

- [ ] Add `<owner>.dyndns.<domain>` for every user in addition to the existing `<device>.<owner>.dyndns.<domain>` names. Decide which address the owner name tracks when a user has several devices and how updates and removals are handled.
- [ ] Evaluate LDAP authentication for PowerAdmin and integrate it if supported; verify that intended LDAP users can sign in and unauthorized users cannot.
- [ ] Let the main admin update every DNS record through PowerAdmin, across all managed zones. Verify record-edit permissions separately from LDAP sign-in and without granting ordinary users the same access.
- [ ] On changes to clients or domains, have Ansible reconcile all affected access restrictions, including Apache `Require forward-dns` rules and any other restrictions derived from those inventories. Check additions, renames and removals so obsolete grants do not linger; verify an unchanged rerun is idempotent.
- [ ] Enable mutual LAN reachability between the VPN server and participating clients, and between client LANs, where feasible. Preserve direct access to each node's own LAN; define which subnets are advertised and how overlapping subnets and return routes are handled.
- [ ] Evaluate an existing open-source GUI for WireGuard maintenance against the project's use cases, including owner/device mapping, DNS integration, LAN routing and Ansible-managed state. If one fits, deploy it using the same Apache virtual-host configuration and access policy as the other admin sites. Define which system owns peer configuration so GUI edits and Ansible runs do not overwrite each other.

## LDAP-backed WireGuard peer configuration

- [ ] Design and validate 389 Directory Server as the source of truth for server-side, user-related WireGuard configuration. Start with a dedicated `ou=wireguard` subtree and a custom schema with project-owned OIDs: one entry per device, linked to its Kolab LDAP owner, with a stable device ID, public key, private key, assigned VPN addresses, and any approved LAN prefixes. Do not require changes to Kolab user forms for the initial design.
  - Private keys may live in LDAP (owner decision, 2026-12-08) only behind access control instructions (ACIs) on `ou=wireguard`: an allow rule for read and write by a dedicated service account or admin group, and an explicit deny rule for read, search and compare of the private-key attribute for everyone else. Add the same protection for any preshared-key attribute. Do not rely on Kolab's existing ACIs, and do not use `selfdn` rules for these attributes.
  - Verify the ACIs with test binds: an unprivileged account must get no value and no match from a search filter on the key attribute, and the effective rights (`aclRights`) must show no read, search or compare access. Disable anonymous binds and keep 389-ds patched (an unrated report describes a 2026 `selfdn` bind-rule bypass through an empty bind DN; check the vendor advisory). Owner self-access to a device key is not part of the first version.
  - Keep private keys out of the LDAP backup dumps that are published through BindFS and WebDAV, or restrict those dumps, and keep them out of Ansible output and logs (`no_log`). Consider 389 DS attribute encryption at rest (not researched). Limit directory access to the attributes and entries each service needs.
  - Use Ansible LDAP modules to manage and read entries, then render the server config from validated directory data. Define migration from existing configs without rotating keys, bootstrap order, and failure handling: an LDAP read error must not be interpreted as an empty inventory.
  - Verify that adding, updating, or removing a device reconciles the peer and its dependent DNS and access restrictions, and that unchanged runs are idempotent. A GUI must use the same source of truth or be read-only for peer management; LDAP sign-in or user sync alone is not enough.

Status 2026-12-20 (owner decisions of the day: LDAP is the source of truth of the whole WireGuard config; a config file that exists before the LDAP setup is saved to LDAP and used from there; later updates go to LDAP and to the file; the owner of a device and the admins read the keys). Written, pushed, not run on a directory server:

- Schema `files/ldap/62wireguard.ldif`, installed by `tasks/ldap/schema.yml`: OIDs under the UUID arc `2.25.192436310437227309310598919406333357324` (no registration needed), attributes `wgPrivateKey`, `wgPublicKey`, `wgPresharedKey`, `wgAddress`, `wgOwner` and the object class `wgDevice`. The key attributes have no matching rule, so no filter can match a key.
- `tasks/wireguard/ldap_setup.yml`: `ou=wireguard` and three ACIs (the owner finds the devices, the owner reads the keys by `userattr wgOwner#USERDN` over TLS, an explicit deny for the keys for everybody but the admin and the owner); the admin has the suffix ACIs of `ldap/sudo_ssh.yml`, the Directory Manager needs none; no `selfdn`.
- `ldap_read.yml` (a failed search stops the play), `ldap_save.yml` (entry added when missing, attributes made equal) and the key order in `generate_wireguard_keys.yml`: inventory, LDAP, config file, new key; the private key of the server from LDAP wins over its saved config (`main.yml`).
- Unit tests `tests/test_wireguard_ldap.py` and `tests/test_wireguard_keys.py` (schema, ACI text, `no_log`, LDAPS, order of the tasks, key order); static only.

Open:

- [ ] Test the ACIs on a real directory server (the container job): bind as an unprivileged account and get no value and no match for the key attributes, `aclRights` shows no read, search or compare; the owner reads the own keys, not those of others; the admin reads all; check that the deny ACI syntax with two `!=` bind rules is accepted and that the schema file loads (nothing here was run).
- [ ] Read the addresses back from LDAP before the pools are numbered, so that adding a user does not shift the addresses of later clients (today `wgAddress` is only saved; `define_vpn_clients.yml` and `pool_addresses.yml` are unchanged).
- [ ] Devices of removed clients or users stay in LDAP (the role only creates, owner decision 2026-12-13); decide whether a removed client's entry and its config directory go.
- [ ] Keep the private keys out of the LDAP backup dumps that are published through BindFS and WebDAV (not checked how they are published), and consider attribute encryption at rest (not researched).
- [ ] Disable anonymous binds and check the vendor advisory for the `selfdn` bypass (the ACIs here do not use `selfdn`); owner is the DN `uid=<user>,ou=people,<suffix>` as in `ldap/sudo_ssh.yml`, so users elsewhere in the tree are not matched.
- [ ] Role-level settings (`listen_port`, `mtu`, `allowed_ips`, `nameservers`) stay in the inventory; decide whether they belong in LDAP.
- [ ] A GUI for peer management must use LDAP as its source (see the item above), or be read-only.
- [ ] Readme, a changelog entry and the 2.8 branch: the key persistence from the file is on `feature/release-2.8` too; the LDAP part is on Kolab only.
