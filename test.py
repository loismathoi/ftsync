#!/usr/bin/env python3
"""Self-check for ftsync.py: python3 test.py"""
import json
import tempfile
from pathlib import Path

import ftsync
from ftsync import dump, load, merge_collection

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


def test_merge():
    s = lambda *ids: {'_id': 'allChannels', 'lastUpdatedAt': 0,
                      'subscriptions': [{'id': i} for i in ids]}
    _, m, _ = merge_collection('profiles.db', {'p': s('a', 'b')},
                               {'p': s('a', 'c')}, {'p': s('b', 'd')})
    assert [x['id'] for x in m['p']['subscriptions']] == ['c', 'd'], m
    profile = {'p': s('a')}
    _, m, _ = merge_collection('profiles.db', profile, profile, {'p': s('b')}, [profile])
    assert [x['id'] for x in m['p']['subscriptions']] == ['b', 'a'], m

    doc = lambda n: {} if n is None else {'x': {'timeWatched': n}}
    for case, base, local, remote, keep_newer, keep_local in MERGE_CASES:
        for name, want in (('history.db', keep_newer), ('settings.db', keep_local)):
            result = merge_collection(name, doc(base), doc(local), doc(remote))
            assert result == (doc(want),) * 3, case

    a, b = doc(1), {'y': {'timeWatched': 2}}
    both = a | b
    for case, base, local, remote, copies, push, want in [
        ('no-files', a, None, None, [], False, None),
        ('no-local', a, None, b, [], False, (b, b, b)),
        ('no-remote', a, a, None, [], False, (a, a, a)),
        ('no-base', None, a, b, [], False, (both, both, both)),
        ('empty-remote', a, a, {}, [], False, ({}, {}, {})),
        ('push', a, a, b, [], True, (None, b, a)),
        ('copy-no-base', None, a, a, [b], False, (both, both, both)),
        ('lost-upload', a, a, b, [a], False, (both, both, both)),
        ('lost-local', a, None, b, [a], False, (both, both, both)),
        ('push-with-copy', a, a, b, [a], True, (None, both, a)),
        ('multiple-copies', a, a, b, [a, doc(2)], False, (doc(2) | b,) * 3),
    ]:
        result = merge_collection('history.db', base, local, remote, copies, push)
        assert result == want, (case, result)

    bounds = {'bounds': {'value': 'here'}}
    other = {'bounds': {'value': 'there'}}
    assert merge_collection('settings.db', None, bounds, other) == (bounds, {}, {})
    assert merge_collection('settings.db', None, bounds, other, push=True) == (None, {}, {})
    assert merge_collection('settings.db', None, {}, {}, [other]) == ({}, {}, {})

    # no base: the same video in both copies is one item, local duplicates stay
    pl = lambda *v: {'_id': 'favorites', 'lastUpdatedAt': 0,
                     'videos': [{'videoId': i, 'playlistItemId': p} for i, p in v]}
    _, m, _ = merge_collection('playlists.db', {}, {'f': pl(('a', 'l1'), ('a', 'l2'), ('b', 'l3'))},
                               {'f': pl(('a', 'r1'), ('c', 'r2'))})
    assert [x['playlistItemId'] for x in m['f']['videos']] == ['l1', 'l2', 'l3', 'r2'], m

    # one video in two different playlists stays in both
    _, m, _ = merge_collection('playlists.db', {},
                               {'f': pl(('a', 'l1')), 'g': pl(('a', 'l2'), ('b', 'l3'))},
                               {'f': pl(('a', 'r1'), ('c', 'r2')), 'g': pl(('a', 'r3'))})
    assert [x['videoId'] for x in m['f']['videos']] == ['a', 'c'], m
    assert [x['videoId'] for x in m['g']['videos']] == ['a', 'b'], m


def test():
    test_merge()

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

        # Nextcloud moves this machine's upload aside and installs another machine's version.
        for missing in (False, True):
            machine = f'race-{missing}'
            shared = ftsync.REMOTE = d / f'cloud-{missing}'
            history = d / machine / 'history.db'
            dump(history, {'v1': v('v1'), 'from-a': v('from-a')})
            on(machine)
            copy = shared / 'history (conflicted copy 2026-12-18).db'
            (shared / 'history.db').rename(copy)
            dump(shared / 'history.db', {'v1': v('v1'), 'from-b': v('from-b')})
            if missing:
                history.unlink()
            on(machine)
            assert not copy.exists()
            assert ids(history) == ids(shared / 'history.db') == ['from-a', 'from-b', 'v1']
            assert ids(ftsync.BASE / 'history.db') == ids(history)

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
