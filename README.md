# FreeTube Sync

ftsync is a launcher that syncs FreeTube data between devices through a shared folder. It uses a 3-way merge so removals are detected and propagate.

<sub>Jump to [install](#installing)</sub> 

## How it works

*Insert fancy graphic*

## Installing
### Prerequisites
Required on all machines that *partake in the sync* ? *should share their history etc*. 
- Linux with `systemd`
- Python 3.9+
- FreeTube installed as flatpak (`io.freetubeapp.FreeTube`), other install types coming Soon&trade;
- Some way to keep a folder identical on multiple machines

For the last one Up- and Downloads to and from the share should happen relatively fast and responsively to prevent file conflicts. Nextcloud worked well for me, as did a samba share on a Pi. Just keep in mind that the shared folder holds all synced FreeTube data as unencrypted JSON, readable by anyone with access to the folder or the server that stores it.

Then, on every machine that should be synced:
```sh
git clone https://github.com/loismathoi/ftsync
cd ftsync
./install.sh
```
The install script overrides FreeTube's desktop entry and points it at `ftsync.py`. The desktop entry currently refers to the cloned folder, so the clone has to stay where it is.

It prompts for the ABSOLUTE path of the shared folder. Currently you have to run `install.sh` again to change it. It then creates two systemd user units, which start the sync when FreeTube opens. While FreeTube is open, its changes are uploaded every 30 minutes (`PUSH_EVERY` in `ftsync.py`). *Last sentence may be too much? or move to USAGE*

### Initial sync
*short description of what happens on initial sync, with share filled/blank and/or new/configured FT install*

## Usage
*short explanation of what you can do with helper functions and what flags are needed. Maybe configuration changes that can be done in `ftsync`?*

## Updateing
```sh
./update.sh
```
Update script pulls from main, updates all systemd units and restarts them, without having to type in shared folder again.

## Uninstalling
```sh
./uninstall.sh
```

`uninstall.sh` stops and removes the systemd units, the desktop entry and the sync state in `~/.local/state/ftsync`. The original FreeTube entry restores itself. FreeTube's data stays untouched. `uninstall.sh` asks before deleting the `.db` files in the shared folder. Other machines running ftsync upload theirs again with their next sync.

## Contributing
*Open to PRs and Issues*

## License
MIT, see [License](LICENSE).
