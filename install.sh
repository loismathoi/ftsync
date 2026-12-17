#!/bin/sh
# Point the FreeTube desktop entry at ftsync.py.
set -eu

REPO="$(cd "$(dirname "$0")" && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ENTRY="io.freetubeapp.FreeTube.desktop"
DEFAULT_REMOTE="$HOME/freetube-sync"

# Step 1: Ask for the shared folder, Enter takes the default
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

# Step 2: Find FreeTube's own desktop entry, system Flatpak first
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

# Step 3: Copy the entry with ftsync.py as its start command
cmd="env \"FTSYNC_REMOTE=$remote\" python3 \"$REPO/ftsync.py\" %u"
cmd="$(printf '%s' "$cmd" | sed 's/[&|\\]/\\&/g')"  # escape & | \ for sed

mkdir -p -v "$APPS"
sed "s|^Exec=.*|Exec=$cmd|" "$src" >"$APPS/$ENTRY"
echo "installed $APPS/$ENTRY"
