#!/bin/bash
# Full + incremental tar backup with chain-aware retention.
# usage: mailserver-incremental-backup NAME PATH...   (PATH may end in *)
# FULL_EVERY_DAYS: a new full archive after this many days (default 7)
# KEEP_DAYS: a chain (full + incrementals) is removed once the next full is
#            older than this many days (default 2)
# /run/mailserver-backup-force-full forces a full archive (pre-deploy backup).
set -euo pipefail
export LC_ALL=C
name=$1; shift
full_days=${FULL_EVERY_DAYS:-7}
keep_days=${KEEP_DAYS:-2}
dir=/backup/$name
state=/var/lib/mailserver-backup
snar=$state/$name.snar
mkdir -p "$dir" "$state"

# Sorted archive names; $1 = full or any (full and incr)
list_archives() {
  if [ "$1" = full ]; then
    find "$dir" -mindepth 1 -maxdepth 1 -name '*.full.tar.bz2' -printf '%f\n' | sort
  else
    find "$dir" -mindepth 1 -maxdepth 1 \( -name '*.full.tar.bz2' -o -name '*.incr.tar.bz2' \) -printf '%f\n' | sort
  fi
}

paths=()
for p in "$@"; do for f in $p; do paths+=("$f"); done; done

ts=$(date -Iminutes)
newest_full=$(list_archives full | tail -n 1 || true)
mode=incr
if [ -e /run/mailserver-backup-force-full ] || [ -z "$newest_full" ] \
   || [ ! -e "$snar" ] \
   || [ -n "$(find "$dir/$newest_full" -mmin +$((full_days * 1440 - 120)))" ]; then
  mode=full
fi

out=$dir/$name-$ts.$mode.tar.bz2
tmp=$snar.new
if [ "$mode" = full ]; then rm -f "$tmp"; else cp -p "$snar" "$tmp"; fi

rc=0
tar --create --bzip2 --verbose --ignore-failed-read \
    --listed-incremental="$tmp" --file="$out.part" "${paths[@]}" || rc=$?
if [ "$rc" -gt 1 ]; then          # 1 = "file changed as we read it"
  rm -f "$out.part" "$tmp"; exit "$rc"
fi
mv "$out.part" "$out"
mv "$tmp" "$snar"

# Retention: drop a chain only when the NEXT full is older than keep_days
mapfile -t fulls < <(list_archives full)
for ((i = 0; i < ${#fulls[@]} - 1; i++)); do
  cur=${fulls[i]}; next=${fulls[i+1]}
  if [ -n "$(find "$dir/$next" -mmin +$((keep_days * 1440)))" ]; then
    while read -r f; do
      if [[ "$f" > "$cur" || "$f" == "$cur" ]] && [[ "$f" < "$next" ]]; then
        rm -f -- "$dir/$f"
      fi
    done < <(list_archives any)
  fi
done
# Old-style single archives
find "$dir" -mindepth 1 -maxdepth 1 -name '*.tar.bz2' \
  ! -name '*.full.tar.bz2' ! -name '*.incr.tar.bz2' -mtime +"$keep_days" -delete
