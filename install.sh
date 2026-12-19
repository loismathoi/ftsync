#!/bin/sh
# Point the FreeTube desktop entry at ftsync.py.
set -eu

REPO="$(cd "$(dirname "$0")" && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
ENTRY="io.freetubeapp.FreeTube.desktop"
DEFAULT_REMOTE="$HOME/freetube-sync"

# Ask for the shared folder, Enter takes the default
printf 'Shared folder [%s]: ' "$DEFAULT_REMOTE"
read -r remote || :
remote="${remote:-$DEFAULT_REMOTE}"

# Replace a leading ~ with the home folder
case "$remote" in
    \~ | \~/*) remote="$HOME${remote#\~}" ;;
esac

case "$remote" in
    /*) ;;
    *)
        echo "not an absolute path: $remote" >&2
        exit 1
        ;;
esac

# Find FreeTube's own desktop entry, system Flatpak first
src=""
for dir in /var/lib/flatpak "$HOME/.local/share/flatpak"; do
    f="$dir/exports/share/applications/$ENTRY"
    if [ -f "$f" ]; then
        src="$f"
        break
    fi
done

if [ -z "$src" ]; then
    echo "no FreeTube Flatpak found, install io.freetubeapp.FreeTube first" >&2
    exit 1
fi

# Copy the entry with ftsync.py as its start command
cmd="env \"FTSYNC_REMOTE=$remote\" python3 \"$REPO/ftsync.py\" %u"
cmd="$(printf '%s' "$cmd" | sed 's/[&|\\]/\\&/g')"  # escape & | \ for sed

mkdir -p -v "$APPS"
sed "s|^Exec=.*|Exec=$cmd|" "$src" >"$APPS/$ENTRY"
echo "installed $APPS/$ENTRY"

# Install the systemd units, which also sync when FreeTube starts another way
mkdir -p -v "$UNITS"

# Every sync changes the watched folder too, so do not limit the starts
cat >"$UNITS/ftsync.service" <<EOF
[Unit]
Description=Sync FreeTube data while FreeTube runs
StartLimitIntervalSec=0

[Service]
Environment="FTSYNC_REMOTE=$remote"
ExecStart=/usr/bin/python3 "$REPO/ftsync.py" watch
EOF

# Watch the folder, systemd does not notice the SingletonLock symlink itself
cat >"$UNITS/ftsync.path" <<EOF
[Unit]
Description=Start the FreeTube sync when FreeTube opens

[Path]
PathChanged=%h/.var/app/io.freetubeapp.FreeTube/config/FreeTube

[Install]
WantedBy=paths.target
EOF

systemctl --user daemon-reload
systemctl --user enable ftsync.path
systemctl --user restart ftsync.path
systemctl --user try-restart ftsync.service
echo "installed $UNITS/ftsync.path and ftsync.service"
