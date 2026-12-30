#!/bin/sh
# Check commits against CONTRIBUTING.md: ./check_commits.sh BASE [HEAD]
set -eu

commits="$(git rev-list --reverse "$1..${2:-HEAD}")"
status=0

fail() {
    echo "$(git log -1 --format='%h %s' "$commit"): $1" >&2
    status=1
}

for commit in $commits; do
    if git rev-parse -q --verify "$commit^2" >/dev/null; then
        fail "merge commit, rebase instead"
        continue
    fi
    if git log -1 --format=%s "$commit" | grep -qE '.{51}'; then
        fail "subject is longer than 50 characters"
    fi
    # A line without spaces is a URL that cannot be wrapped
    if git log -1 --format=%b "$commit" | grep -E '.{73}' | grep -qvE '^(- )?[^ ]+$'; then
        fail "body line is longer than 72 characters"
    fi
    files="$(git diff-tree --root --no-commit-id --name-only -r "$commit")"
    if echo "$files" | grep -q '\.md$' && echo "$files" | grep -qv '\.md$'; then
        fail "mixes .md with other files"
    fi
done

exit "$status"
