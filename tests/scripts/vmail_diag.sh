#!/usr/bin/env bash
# Show the owner numbers of /var/vmail and the vmail account, for the message
# of a failed check in tests/postfix_tasks.yml.
set -u

ls -ldn /var/vmail
getent passwd vmail
id vmail
