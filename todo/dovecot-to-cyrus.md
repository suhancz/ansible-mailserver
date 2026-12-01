# Dovecot to Cyrus: mail migration details

Companion to the existing [migration checklist](migration.md). This plan does not add a separately counted item.

## Copy mail before cutover

- Keep an untouched Dovecot backup and rehearse rollback. Do not treat Dovecot Maildir files as a native Cyrus restore.
- If both servers can run at once, use `imapsync` for a one-way initial copy from Dovecot to Cyrus. Keep Dovecot authoritative and keep clients off Cyrus during the initial copy. At cutover, pause mailbox writes and queue incoming mail, run a final incremental copy, verify it, then switch delivery and clients.
- If the servers cannot overlap, copy via a temporary IMAP server or use a tested local export and import with IMAP APPEND. `imapsync` requires two IMAP endpoints; it does not read or write a local export. Verify that the offline route preserves folders, flags, and original message dates. Do not remove Dovecot if the export or rehearsal fails.

## Verify before switching

- Pilot a representative mailbox. Check folder mapping, separators, special-use folders, message counts per folder, read and flagged status, original message dates, and sample attachments. Check shared folders and permissions separately. Clients may need to resync if UIDVALIDITY changes.
- Handle subscriptions, Sieve rules, contacts, and calendars separately. Keep the source backup through cutover and define how to reconcile any mail delivered to Cyrus before a rollback.

## Review duplicates after the copy

- Use normal message matching to avoid creating new copies on reruns. Leave destination deletion and cross-folder duplicate skipping off during migration.
- Report candidates within each folder. Do not delete based only on Message-ID or remove intentional copies across folders. Compare message content, flags, and dates before approving cleanup, and keep a rollback copy.

Migration verifies that Dovecot mail arrives intact. Cyrus restore testing separately verifies recovery from Cyrus backups. The four-case restore-condition test verifies archive selection, not mailbox recovery.

Reference: [imapsync documentation](https://imapsync.lamiral.info/).
