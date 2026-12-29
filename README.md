# ftsync

Launcher that syncs FreeTube data between machines through a synced folder, with a 3-way merge so removals propagate.

## Requirements

- Linux with systemd and Python 3.9 or newer
- FreeTube installed as a Flatpak (`io.freetubeapp.FreeTube`)
- A shared folder, kept identical on all machines by Nextcloud or a similar sync tool

Other FreeTube install types are currently not supported.

## Installation

On every machine that should sync:

```sh
git clone https://github.com/loismathoi/ftsync
cd ftsync
./install.sh
```

`install.sh` copies FreeTube's desktop entry into `~/.local/share/applications` and points it at `ftsync.py`. The entry refers to the cloned folder, so the clone has to stay where it is.

`install.sh` prompts for the shared folder as an absolute path (defaults to `~/freetube-sync`) and writes it into the desktop entry. Run `install.sh` again to change it.

`install.sh` also enables the systemd user unit `ftsync.path`, which starts the sync when FreeTube opens. After an update of ftsync, `install.sh` has to be run again.

## Usage

FreeTube is started from the app menu or dock as before. ftsync syncs before FreeTube opens and again after it closes. A failed sync shows a desktop notification, and FreeTube starts anyway. While FreeTube is open, its changes are uploaded every 30 minutes. Starting FreeTube any other way, for example with `flatpak run`, only skips the sync before it opens.

Manual sync while FreeTube is closed, and the self-check. The manual sync uses `~/freetube-sync` and ignores what folder is specified when running `install.sh`. Can be run on another folder specifying `FTSYNC_REMOTE`, for example `FTSYNC_REMOTE=~/some_subfolder/FreeTube-sync ./ftsync.py sync`:

```sh
./ftsync.py sync
./test.py
```

### What gets synced

Profiles with their subscriptions, playlists, watch history, search history and settings.

### First sync on a machine

A fresh FreeTube install gets the shared data before FreeTube starts for the first time. A machine that already has FreeTube data merges it with the shared copy instead. That first merge removes nothing:

- Settings: where both differ, the joining machine's values are kept.
- Profiles: subscriptions from both are combined; name and colors come from the joining machine.
- Playlists: videos from both are combined, and a video in the same playlist on both sides appears once. Name and description come from the side edited last.
- Watch history and search history: combined; for the same video, the later watch is kept.

The state of each machine's last sync lives in `~/.local/state/ftsync`. It lets the merge tell a removal on one machine from an addition on another, and it is never shared.

If Nextcloud saves a `(conflicted copy ...).db` file after simultaneous uploads, ftsync merges its entries back in like a first sync, then removes the copy. This keeps additions from both machines, but can bring back an entry deleted since the copy was made.

## Security

Databases of FreeTube data get saved in plain JSON to the shared folder. If that folder is exposed on the network, make sure it's secured/encrypted accordingly.

## Uninstall

```sh
./uninstall.sh
```

`uninstall.sh` stops and removes the systemd units, the desktop entry and the sync state in `~/.local/state/ftsync`. The original FreeTube entry restores itself. FreeTube's data stays untouched. `uninstall.sh` asks before deleting the `.db` files in the shared folder. Other machines running ftsync upload theirs again at their next sync.

## License

MIT, see [LICENSE](LICENSE).
