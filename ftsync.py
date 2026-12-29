#!/usr/bin/env python3
"""Sync FreeTube data between machines through a shared folder.

Usage: ftsync.py [URL]   sync, run FreeTube, sync again
       ftsync.py sync    sync only (FreeTube must be closed)
       ftsync.py watch   while FreeTube runs: upload every 30 minutes, sync after it

Each sync is a 3-way merge of the local FreeTube data, the shared copy in
$FTSYNC_REMOTE or ~/freetube-sync (the remote), and the state of the last
sync on this machine (the base). The base tells an addition on one side from a
removal on the other. Without a base, both sides count as additions and
merge. A missing local file adopts the shared copy, which seeds a fresh
install before FreeTube's first start.

Only the Flatpak install is supported.
"""
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

APP = 'io.freetubeapp.FreeTube'
LOCAL = Path.home() / '.var/app' / APP / 'config/FreeTube'
# seconds between flatpak ps calls. watch misses a close if FreeTube is open again
# before the next call, then changes sync at the next push or close instead.
POLL = 5
PUSH_EVERY = 30 * 60  # seconds
REMOTE = Path(os.environ.get('FTSYNC_REMOTE') or Path.home() / 'freetube-sync')
# An empty XDG variable counts as unset, as the XDG spec says.
BASE = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'ftsync'
# settings that stay per machine
LOCAL_ONLY = {
    'bounds',  # window properties
}


def notify(msg):
    print(msg, file=sys.stderr)
    try:
        subprocess.run(['notify-send', 'FreeTube sync failed', msg], check=False)
    except FileNotFoundError:
        pass


def merge3(base, local, remote, conflict):
    """3-way merge of dicts id -> doc; a missing doc is None. First match applies:

    - local == remote, or remote == base: take local
    - local == base: take remote
    - one side None: edit overrules deletion, take the other
    - else: conflict(base, local, remote)

    A None result drops the id. Empty base: both sides are kept.
    """
    merged = {}
    for id in list(local) + [i for i in remote if i not in local]:
        in_base = base.get(id)
        in_local = local.get(id)
        in_remote = remote.get(id)
        if in_local == in_remote or in_remote == in_base:
            doc = in_local
        elif in_local == in_base:
            doc = in_remote
        elif in_local is None or in_remote is None:
            doc = in_local or in_remote
        else:
            doc = conflict(in_base, in_local, in_remote)
        if doc is not None:
            merged[id] = doc
    return merged


def newer(field):
    return lambda _B, L, R: R if (R.get(field) or 0) > (L.get(field) or 0) else L


def nested(field, key, match=None):
    """Merge a doc whose `field` is a list of items identified by `key`.

    Without a base, a remote item whose `match` value a local item has is
    the same item added on both machines and is dropped.
    """
    def conflict(B, L, R):
        idx = lambda d: {i[key]: i for i in (d or {}).get(field, [])}
        local, remote = idx(L), idx(R)
        if B is None and match:
            seen = {i[match] for i in local.values()}
            remote = {k: i for k, i in remote.items() if i[match] not in seen}
        doc = dict(newer('lastUpdatedAt')(B, L, R))
        doc[field] = list(merge3(idx(B), local, remote, lambda _b, l, _r: l).values())
        return doc
    return conflict


# file: (document key, conflict resolver)
COLLECTIONS = {
    'profiles.db': ('_id', nested('subscriptions', 'id')),
    'playlists.db': ('_id', nested('videos', 'playlistItemId', 'videoId')),
    'history.db': ('videoId', newer('timeWatched')),
    'search-history.db': ('_id', newer('lastUpdatedAt')),
    'settings.db': ('_id', lambda _B, L, _R: L),
}


def load(path, key):
    """Read a NeDB file: one JSON doc per line, a later line replaces an earlier one."""
    docs = {}
    lines = path.read_text(encoding='utf-8').splitlines()
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            o = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1:
                continue  # FreeTube is still appending this line
            raise
        if '$$indexCreated' in o:
            continue
        if o.get('$$deleted'):
            docs = {k: v for k, v in docs.items() if v['_id'] != o['_id']}
            continue
        docs[o[key]] = o
    return docs


def load_if_exists(path, key):
    """None if there is no file. Any other error raises: an unreachable share is not empty."""
    try:
        return load(path, key)
    except FileNotFoundError:
        return None


def prepare_base():
    """Under the sync lock, keep only snapshots belonging to this shared folder."""
    remote = REMOTE.resolve()
    if BASE.resolve() in (remote, LOCAL.resolve()):
        raise ValueError('Sync state must be separate from the local and shared data')
    marker = BASE / 'remote'
    try:
        if marker.read_text(encoding='utf-8') == str(remote):
            return
    except FileNotFoundError:
        pass

    # Invalidate even collections missing on both sides. An interrupted switch
    # must never leave the new folder tagged with the previous folder's data.
    for name in COLLECTIONS:
        (BASE / name).unlink(missing_ok=True)
    tmp = BASE / 'remote~'
    tmp.write_text(str(remote), encoding='utf-8')
    tmp.replace(marker)


def dump(path, docs):
    text = ''.join(json.dumps(o, ensure_ascii=False, separators=(',', ':')) + '\n'
                   for o in docs.values())
    if path.exists() and path.read_text(encoding='utf-8') == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '~')  # Nextcloud ignores *~ by default
    tmp.write_text(text, encoding='utf-8')
    tmp.replace(path)


def sync(push=False):
    BASE.mkdir(parents=True, exist_ok=True)
    with open(BASE / 'lock', 'w') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        prepare_base()
        for name, (key, conflict) in COLLECTIONS.items():
            local_file, remote_file, base_file = LOCAL / name, REMOTE / name, BASE / name
            # Read each file once: a share that returns mid-sync must not count as both
            # missing and there.
            local = load_if_exists(local_file, key)
            remote = load_if_exists(remote_file, key)
            if local is None and remote is None:
                continue  # nothing on either side, do not create empty files
            keep = {k: v for k, v in (local or {}).items() if k in LOCAL_ONLY}
            if local is None:
                base = local = remote  # fresh install or lost file: adopt the shared copy
            elif remote is None:
                base = remote = {}  # shared copy lost or not there yet: upload, delete nothing
            else:
                base = load_if_exists(base_file, key) or {}  # no base yet: empty, so both sides merge
            # A Nextcloud conflict copy holds this machine's upload that lost a race.
            copies = sorted(REMOTE.glob(f'{name[:-3]} (conflicted copy*).db'))
            local, remote, base = ({k: v for k, v in d.items() if k not in LOCAL_ONLY}
                                   for d in (local, remote, base))
            merged = merge3(base, local, remote, conflict)
            for copy in copies:
                merged = merge3(base, merged, load(copy, key), conflict)
            # Base last: a sync cut short anywhere before it merges again correctly.
            if not push:  # FreeTube holds it in memory and would overwrite it
                dump(local_file, merged | keep)
            dump(remote_file, merged)
            for copy in copies:
                copy.unlink()
            # Push: base is what local holds, so remote news arrives at the next full sync.
            dump(base_file, local if push else merged)


def listed():
    ps = subprocess.run(['flatpak', 'ps', '--columns=application'],
                        capture_output=True, text=True, check=True)
    return APP in ps.stdout.split()


def running():
    # Electron's SingletonLock outlives a crash, flatpak ps lags behind a close.
    if not os.path.lexists(LOCAL / 'SingletonLock'):
        return False
    return listed()


def wait_exit():
    for _ in range(PUSH_EVERY // POLL):
        if not listed():
            return True
        time.sleep(POLL)
    return False


def launch(args):
    subprocess.run(['flatpak', 'run', '--file-forwarding', APP, '@@u', *args, '@@'],
                   check=False)


def safe_sync(push=False):
    try:
        sync(push)
    except Exception as e:  # noqa: BLE001  a failed sync must not block FreeTube
        notify(repr(e))


def watch():
    if not running():
        return
    safe_sync(push=True)
    while not wait_exit():
        safe_sync(push=True)
    safe_sync()


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['test']:  # moved, must not sync and start FreeTube
        raise SystemExit('the self-check is ./test.py')
    elif args == ['sync']:
        if running():
            raise SystemExit('close FreeTube first')
        sync()
    elif args == ['watch']:
        watch()
    else:
        # Already running: launch only hands args to the open window.
        if running():
            launch(args)
        else:
            safe_sync()
            launch(args)  # returns when FreeTube exits
            safe_sync()
