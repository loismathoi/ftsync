# Agent instructions

Read `CONTRIBUTING.md` first, its rules apply to every change.

- Never run `test_vm.sh`, `install.sh`, `update.sh` or `uninstall.sh` on a real machine. They change the user's FreeTube data or systemd units.
- Never sync real FreeTube data. For a manual run, point `HOME`, `XDG_STATE_HOME` and `FTSYNC_REMOTE` at temporary folders.
- For a change to the merge, extend `MERGE_CASES` in `test.py`.
- Add new scripts to the `shellcheck` line in `.github/workflows/check.yml`.
- Leave the checklist in the pull request for the person to tick.
