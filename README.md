# FreeTube Sync

ftsync is a launcher that syncs FreeTube data between devices through a shared folder. It uses a 3-way merge so removals are detected and propagate.

<sub>Jump to [install](#installing)</sub> 

## How it works

Every sync compares three versions: the local data, the shared copy, and a copy of the local state from the last sync. The last one tells an addition on one machine from a removal on the other.

| FreeTube state | Action |
|---|---|
| FreeTube is started from the app menu | full sync, then FreeTube opens |
| FreeTube is open | local changes are uploaded when it opens and every 30 minutes |
| FreeTube closes | full sync |

Profiles with their subscriptions, playlists, watch history, search history and settings are synced.

If the same entry changed on two machines, watch and search history keep the later version. Settings keep the version of the machine that syncs last. An entry removed on one machine and changed on the other is kept.

## Installing
### Prerequisites
Required on all machines that should share their data:
- Linux with `systemd`
- Python 3.9+
- FreeTube installed as flatpak (`io.freetubeapp.FreeTube`), other install types coming Soon&trade;
- Some way to keep a folder identical on multiple machines

For the last one uploads and downloads to and from the share should happen relatively fast and responsively to prevent file conflicts. Nextcloud worked well for me, as did a samba share on a Pi. Just keep in mind that the shared folder holds all synced FreeTube data as unencrypted JSON, readable by anyone with access to the folder or the server that stores it.

Then, on every machine that should be synced:
```sh
git clone https://github.com/loismathoi/ftsync
cd ftsync
./install.sh
```
The install script overrides FreeTube's desktop entry and points it at `ftsync.py`. The desktop entry and the systemd service currently refer to the cloned folder, so the clone has to stay where it is.

It prompts for the absolute path of the shared folder, `~/folder` works too. Enter takes the default `~/freetube-sync`. Currently you have to run `install.sh` again to change it. It then creates two systemd user units, which start the sync when FreeTube opens.

### Initial sync
| | Shared folder empty | Shared folder has data |
|---|---|---|
| **FreeTube never started** | nothing to sync yet | FreeTube starts with the shared data |
| **FreeTube has data** | data is uploaded | both are merged |

The first merge removes nothing:
- Subscriptions, playlists and history from both sides are combined.
- A video that is in the same playlist on both sides is kept once.
- Where settings differ, the machine that joins keeps its own, and they then spread to the others.

So the machine whose settings you want to keep should be set up last.

## Usage
Use FreeTube from the app menu. If a sync fails you get a desktop notification and FreeTube launches normally.

While FreeTube is open it does not receive changes from other machines. They appear on restart.

Launching FreeTube another way, for example with `flatpak run`, skips the pre-launch sync.

To sync by hand, close FreeTube and run:
```sh
FTSYNC_REMOTE=/path/to/shared/folder ./ftsync.py sync
```
Without `FTSYNC_REMOTE` the script uses `~/freetube-sync`, even if you chose another folder in `install.sh`.

### Configuration
There is no config file yet. These values are at the top of `ftsync.py`:
- `PUSH_EVERY`: seconds between uploads while FreeTube is open
- `LOCAL_ONLY`: settings that should stay local, for example `'baseTheme'`. Change it on every machine before the next sync, otherwise the setting gets removed on the others.

Changes apply the next time FreeTube starts.

## Updating
```sh
./update.sh
```
Update script pulls the clone's current branch, updates the desktop entry and all systemd units and restarts them, without having to type in shared folder again.

Update also needs to be run when FreeTube changes its icon or link handling, since ftsync uses a copy of FreeTube's desktop entry.

## Uninstalling
```sh
./uninstall.sh
```

`uninstall.sh` stops and removes the systemd units, the desktop entry and the sync state in `~/.local/state/ftsync`. The original FreeTube entry restores itself. FreeTube's data stays untouched. `uninstall.sh` asks before deleting the `.db` files in the shared folder. Other machines running ftsync upload theirs again with their next sync.

## Contributing
Issues and pull requests are welcome. For a bug, include your distro and the output of `journalctl --user -u ftsync.service`.

Before opening a pull request, run:
```sh
python3 test.py
ruff check .
shellcheck *.sh
```
> [!WARNING]
> `test_vm.sh` deletes FreeTube data, so only run it in an isolated environment.

## License
MIT, see [License](LICENSE).
