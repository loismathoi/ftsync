#!/bin/sh
# Undo install.sh, and optionally delete the shared data.
set -eu

APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
BASE="${XDG_STATE_HOME:-$HOME/.local/state}/ftsync"
ENTRY="io.freetubeapp.FreeTube.desktop"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

# Read the shared folder from the service before it gets deleted
remote=""
if [ -f "$UNITS/ftsync.service" ]; then
    remote="$(sed -n 's/^Environment="FTSYNC_REMOTE=\(.*\)"$/\1/p' "$UNITS/ftsync.service")"
fi

# Stop the units if present, the service may be running a watch
systemctl --user disable --now ftsync.path || :
systemctl --user stop ftsync.service || :

rm -f "$UNITS/ftsync.service" "$UNITS/ftsync.path"
systemctl --user daemon-reload

rm -f "$APPS/$ENTRY"
rm -rf "$BASE"

if [ -n "$remote" ]; then
  printf 'Delete shared data in %s? [y/N] ' "$remote"
  read -r ans || :
  case "$ans" in
    y | Y) rm -fv "$remote"/*.db ;;
  esac
fi
