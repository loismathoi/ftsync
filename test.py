#!/usr/bin/env python3
"""Self-check for ftsync.py: python3 test.py"""
import json
import tempfile
from pathlib import Path

import ftsync
from ftsync import COLLECTIONS, dump, load, merge3

# Every way one entry can differ between two machines. Numbers are versions, None
# is a missing entry. If both sides changed it, history and searches keep the
# later version, everything else keeps the one on this machine.
MERGE_CASES = [
    # case                          base  local  remote  keep-newer  keep-local
    ('unchanged',                   1,    1,     1,      1,          1),
    ('added-here',                  None, 1,     None,   1,          1),
    ('added-there',                 None, None,  1,      1,          1),
    ('added-both-same',             None, 1,     1,      1,          1),
    ('added-both-later-here',       None, 2,     1,      2,          2),
    ('added-both-later-there',      None, 1,     2,      2,          1),
    ('changed-here',                1,    2,     1,      2,          2),
    ('changed-there',               1,    1,     2,      2,          2),
    ('changed-both-same',           1,    2,     2,      2,          2),
    ('changed-both-later-here',     1,    3,     2,      3,          3),
    ('changed-both-later-there',    1,    2,     3,      3,          2),
    ('removed-here',                1,    None,  1,      None,       None),
    ('removed-there',               1,    1,     None,   None,       None),
    ('removed-both',                1,    None,  None,   None,       None),
    ('removed-here-changed-there',  1,    None,  2,      2,          2),
    ('changed-here-removed-there',  1,    2,     None,   2,          2),
]


def test():
    s = lambda *ids: {'_id': 'allChannels', 'lastUpdatedAt': 0,
                      'subscriptions': [{'id': i} for i in ids]}
    f = COLLECTIONS['profiles.db'][1]
    m = merge3({'p': s('a', 'b')}, {'p': s('a', 'c')}, {'p': s('b', 'd')}, f)
    assert [x['id'] for x in m['p']['subscriptions']] == ['c', 'd'], m

    doc = lambda n: {} if n is None else {'x': {'timeWatched': n}}
    for case, base, local, remote, keep_newer, keep_local in MERGE_CASES:
        for conflict, want in ((COLLECTIONS['history.db'][1], keep_newer),
                               (COLLECTIONS['settings.db'][1], keep_local)):
            assert merge3(doc(base), doc(local), doc(remote), conflict) == doc(want), case

    # no base: the same video in both copies is one item, local duplicates stay
    pl = lambda *v: {'_id': 'favorites', 'lastUpdatedAt': 0,
                     'videos': [{'videoId': i, 'playlistItemId': p} for i, p in v]}
    m = merge3({}, {'f': pl(('a', 'l1'), ('a', 'l2'), ('b', 'l3'))},
               {'f': pl(('a', 'r1'), ('c', 'r2'))}, COLLECTIONS['playlists.db'][1])
    assert [x['playlistItemId'] for x in m['f']['videos']] == ['l1', 'l2', 'l3', 'r2'], m

    # one video in two different playlists stays in both
    m = merge3({}, {'f': pl(('a', 'l1')), 'g': pl(('a', 'l2'), ('b', 'l3'))},
               {'f': pl(('a', 'r1'), ('c', 'r2')), 'g': pl(('a', 'r3'))},
               COLLECTIONS['playlists.db'][1])
    assert [x['videoId'] for x in m['f']['videos']] == ['a', 'c'], m
    assert [x['videoId'] for x in m['g']['videos']] == ['a', 'b'], m

    # load skips a half-written last line, raises on any other
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / 'history.db'
        p.write_text('{"_id":"a","videoId":"v1"}\n{"_id":"b","vid')
        assert list(load(p, 'videoId')) == ['v1']
        p.write_text('{"_id":"b","vid\n{"_id":"a","videoId":"v1"}\n')
        try:
            load(p, 'videoId')
        except json.JSONDecodeError:
            pass
        else:
            raise AssertionError('load did not raise on a broken middle line')

    # A base from a different shared folder must not turn additions into removals.
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        ftsync.BASE, ftsync.LOCAL = d / 'state', d / 'local'
        ftsync.REMOTE = d / 'first'
        history = ftsync.LOCAL / 'history.db'
        mine = {'mine': {'_id': '1', 'videoId': 'mine'}}
        other = {'other': {'_id': '2', 'videoId': 'other'}}
        dump(history, mine)
        ftsync.sync()
        (ftsync.BASE / 'keep').touch()
        dump(ftsync.BASE / 'search-history.db', mine)

        ftsync.REMOTE = d / 'second folder'
        shared = ftsync.REMOTE / 'history.db'
        dump(shared, other)
        ftsync.sync()
        assert load(history, 'videoId') == load(shared, 'videoId') == mine | other
        assert load(d / 'first/history.db', 'videoId') == mine
        assert (ftsync.BASE / 'keep').exists()
        assert not (ftsync.BASE / 'search-history.db').exists()

        # Once the new folder has a base, real removals propagate again.
        dump(shared, other)
        ftsync.sync()
        assert load(history, 'videoId') == other

        # A misconfigured state directory must never erase a user's databases.
        ftsync.BASE = ftsync.REMOTE
        try:
            ftsync.sync()
        except ValueError:
            pass
        else:
            raise AssertionError('sync accepted the shared folder as its state')
        assert load(shared, 'videoId') == other

    # Machines a, b, c share one remote folder.
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        REMOTE = ftsync.REMOTE = d / 'remote'

        def on(machine, push=False):
            ftsync.LOCAL, ftsync.BASE = d / machine, d / f'{machine}-base'
            ftsync.sync(push=push)

        v = lambda i: {'_id': f'{i}-id', 'videoId': i, 'timeWatched': 1}
        ids = lambda p: sorted(load(p, 'videoId'))

        # first machine, FreeTube never started, empty remote: nothing written
        on('c')
        assert not (d / 'c').exists() and not REMOTE.exists()

        dump(d / 'a/history.db', {'v1': v('v1'), 'v2': v('v2')})
        dump(d / 'a/settings.db', {'bounds': {'_id': 'bounds', 'value': 'a'},
                                   'theme': {'_id': 'theme', 'value': 'dark'}})
        on('a')
        assert ids(REMOTE / 'history.db') == ['v1', 'v2']
        assert sorted(load(REMOTE / 'settings.db', '_id')) == ['theme']

        # fresh install: missing data folder is seeded from the remote
        on('b')
        assert ids(d / 'b/history.db') == ['v1', 'v2']

        # removal on b reaches a, a keeps its own bounds
        dump(d / 'b/history.db', {'v2': v('v2')})
        on('b')
        on('a')
        assert ids(d / 'a/history.db') == ['v2']
        assert load(d / 'a/settings.db', '_id')['bounds']['value'] == 'a'

        # a lost local file is restored, not deleted everywhere
        (d / 'a/history.db').unlink()
        on('a')
        assert ids(REMOTE / 'history.db') == ids(d / 'a/history.db') == ['v2']

        # a lost shared file is restored, not deleted everywhere
        (REMOTE / 'history.db').unlink()
        on('a')
        assert ids(REMOTE / 'history.db') == ids(d / 'a/history.db') == ['v2']

        # an unreachable shared file stops the sync. A symlink loop stands in for a
        # share that is down: exists() is False, reading raises.
        (REMOTE / 'history.db').rename(d / 'away.db')
        (REMOTE / 'history.db').symlink_to('history.db')
        try:
            on('a')
        except OSError:
            pass
        else:
            raise AssertionError('sync did not raise on an unreachable shared file')
        (d / 'away.db').replace(REMOTE / 'history.db')
        on('a')
        assert ids(REMOTE / 'history.db') == ids(d / 'a/history.db') == ['v2']

        # machine with its own data but no base merges, drops nothing
        dump(d / 'e/history.db', {'v3': v('v3')})
        on('e')
        assert ids(REMOTE / 'history.db') == ids(d / 'e/history.db') == ['v2', 'v3']

        # push while FreeTube runs: upload only, remote removals apply at the next full sync
        dump(d / 'e/history.db', {'v3': v('v3')})
        on('e')
        dump(d / 'a/history.db', {'v2': v('v2'), 'v4': v('v4')})
        on('a', push=True)
        assert ids(REMOTE / 'history.db') == ['v3', 'v4']
        assert ids(d / 'a/history.db') == ['v2', 'v4']
        on('a')
        assert ids(REMOTE / 'history.db') == ids(d / 'a/history.db') == ['v3', 'v4']

    # wait_exit tells an exit from a timeout, here after 2 polls
    ftsync.PUSH_EVERY, ftsync.POLL = 2, 1
    ftsync.listed = lambda: next(answers)
    answers = iter([True, False])
    assert ftsync.wait_exit()
    answers = iter([True, True])
    assert not ftsync.wait_exit()

    # watch pushes on open and after each timeout, full sync after the exit
    pushes = []
    ftsync.sync = pushes.append
    ftsync.running = lambda: True
    answers = iter([True, True, True, False])
    ftsync.watch()
    assert pushes == [True, True, False], pushes

    print('ok')


if __name__ == '__main__':
    test()
