# Kolab OpenPGP support

[Index](../TODO.md)

- [ ] Verify GPG support in Kolab webmail. Check whether the deployed Roundcube version ships Enigma and whether the role enables it with compatible GnuPG and PHP dependencies. Decide whether to support server-side keys (Enigma), client-held keys, or both. Test signing, signature verification, encryption, and decryption with disposable keys and an independent OpenPGP client. If Enigma is enabled, verify keyring permissions and backup/restore, and ensure private keys and their backups are not exposed through WebDAV.
