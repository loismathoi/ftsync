#!/bin/sh
set -eux

case "$(uname -n)" in
  *-VM) ;;
  *) echo "this deletes FreeTube data, safeguard prevents running on hosts that dont end in -VM!" >&2; exit 1 ;;
esac

LOCAL="$HOME/.var/app/io.freetubeapp.FreeTube/config/FreeTube"
SHARED="$HOME/shared"
BASE="$HOME/.local/state/ftsync"

# wait until freetube has started and wait for possible crash
wait_open() {
  until flatpak ps --columns=application | grep -q FreeTube; do sleep 1; done
  sleep 5
  flatpak ps --columns=application | grep -q FreeTube
}

rm -rf "$LOCAL" "$SHARED" "$BASE"
mkdir -p "$LOCAL" "$SHARED"

echo '{"_id":"1","videoId":"from-here","title":"a","timeWatched":1}'>"$LOCAL/history.db"
echo '{"_id":"2","videoId":"from-there","title":"a","timeWatched":1}'>"$SHARED/history.db"

FTSYNC_REMOTE="$SHARED" python3 ./ftsync.py &
wait_open

grep -q from-there "$LOCAL/history.db"
echo "ok: launcher pulls before start"

# the other machine adds a video while FreeTube is open, then FreeTube closes
echo '{"_id":"3","videoId":"while-open","title":"a","timeWatched":1}'>>"$SHARED/history.db"
pkill -TERM -x -o freetube
wait

grep -q while-open "$LOCAL/history.db"
cmp "$LOCAL/history.db" "$SHARED/history.db"
echo "ok: both sides are the same after closing"

# this machine adds a video, then FreeTube starts without the launcher
echo "$SHARED" | ./install.sh
echo '{"_id":"4","videoId":"no-launcher","title":"a","timeWatched":1}'>>"$LOCAL/history.db"
flatpak run io.freetubeapp.FreeTube &
wait_open

# FreeTube still open
grep -q no-launcher "$SHARED/history.db"
echo "ok: watch pushes when FreeTube starts without the launcher"

# the other machine adds a video, then FreeTube crashes and leaves its lock behind
echo '{"_id":"5","videoId":"before-crash","title":"a","timeWatched":1}'>>"$SHARED/history.db"
flatpak kill io.freetubeapp.FreeTube
sleep 10

grep -q before-crash "$LOCAL/history.db"
cmp "$LOCAL/history.db" "$SHARED/history.db"
echo "ok: watch syncs after a crash"
