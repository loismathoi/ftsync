#!/bin/sh
# Pull the newest ftsync and install it again with the same shared folder.
set -eu

UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

cd "$(dirname "$0")"

# Read the shared folder from the installed service
remote=""
if [ -f "$UNITS/ftsync.service" ]; then
    remote="$(sed -n 's/^Environment="FTSYNC_REMOTE=\(.*\)"$/\1/p' "$UNITS/ftsync.service")"
fi

if [ -z "$remote" ]; then
    echo "ftsync is not installed, run install.sh first" >&2
    exit 1
fi

git pull --ff-only

printf '%s\n' "$remote" | ./install.sh

systemctl --user try-restart ftsync.service

echo "update successful"
