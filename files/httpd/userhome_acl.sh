#!/bin/sh
# Installed as /etc/profile.d/userhome_acl.sh and read by the login shell of
# every user. The home directory of a new user is made at the first login by
# oddjob (pam_oddjob_mkhomedir, umask 0077) and has the public_html directory
# of /etc/skel, both with mode 0700. This gives the web server an ACL entry:
# search (x) on the home directory and read and search (r-x) on public_html,
# so that the user web sites work. The mode for the others stays as it is.
# The commands run as the user on the own directories, so a symbolic link in
# public_html cannot make them change anything the user could not change.
# Nothing happens when the entries exist, or without public_html.
userhome_acl() {
	[ "$(id -u)" -ge 1000 ] || return 0
	[ "$(stat -c %u -- "$HOME" 2>/dev/null)" = "$(id -u)" ] || return 0
	[ -d "$HOME/public_html" ] || return 0
	[ ! -L "$HOME/public_html" ] || return 0
	command -v setfacl >/dev/null 2>&1 || return 0
	command -v getfacl >/dev/null 2>&1 || return 0
	if ! getfacl -p "$HOME" 2>/dev/null | grep -q '^user:apache:'; then
		setfacl -m 'u:apache:--x,m::--x' -- "$HOME" 2>/dev/null
	fi
	if ! getfacl -p "$HOME/public_html" 2>/dev/null | grep -q '^user:apache:r-x'; then
		setfacl -m 'u:apache:r-x,m::r-x' -- "$HOME/public_html" 2>/dev/null
	fi
	return 0
}
userhome_acl
unset -f userhome_acl
