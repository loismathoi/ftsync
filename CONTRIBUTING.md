# Contributing

## Before you start
Bug fixes and small changes can go straight into a pull request. Ask in the issue first and wait for an OK if:
- the change adds a new interface, file, option or behaviour
- the issue has the `needs-design` label

## Pull requests
- One issue per pull request, unless the issue itself combines several. Keep refactors separate from fixes.
- Explain every change in the diff, including those the issue does not mention.
- Rebase on `main`, do not merge it into your branch.
- Fold review fixes into the commit they belong to and force-push.
- Keep "Allow edits by maintainers" on.

## Checks
These must pass on Linux, macOS or WSL, with unmodified code:
```sh
ruff check .
shellcheck *.sh
python3 test.py
./check_commits.sh main
```
`main` must be up to date with this repository. Native Windows does not work, `ftsync.py` needs `fcntl`.

A bug fix adds a test that fails without it.

> [!WARNING]
> `test_vm.sh` deletes FreeTube data. CI runs it for you. Run it yourself only in a throwaway VM.

## Commits
- One change per commit.
- Imperative subject of at most 50 characters, then a blank line.
- Body as `- ` bullets, lines of at most 72 characters. Longer URLs are fine on their own line.
- Changes to `.md` files go in their own commit, last in the branch.

## Style
- Comment only what the code cannot say, and keep it short.
- No new dependencies.
- Use plain, short sentences in docs and comments.

## AI
AI tools are allowed. A person must review every line of code before the pull request is opened, and answer for it in the review.
- Commits made with AI end with `Assisted-by: <model>`.
- Text written entirely by an agent, such as a pull request description, ends with `Written by <model>.`
