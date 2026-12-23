#!/bin/sh
# Writes the state of work/ (and of origin.git) as text into state.txt.
# For the comparison, setup.sh builds the start once more in .start/, which is
# deleted again at the end. probe.sh runs the program in copies of both.
set -u
cd "$(dirname "$0")" || exit 1
here=$PWD
rm -rf .start
mkdir .start
trap 'rm -rf "$here/.start"' EXIT
sh setup.sh .start > .start/log 2>&1 || { cat .start/log; exit 1; }

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY
unset GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ATTR_NOSYSTEM=1
export GIT_OPTIONAL_LOCKS=0 GIT_PAGER=cat HOME=/nonexistent XDG_CONFIG_HOME=/nonexistent

now() { git -C work -c core.quotePath=false -c color.ui=false "$@"; }
start() { git -C .start/work -c core.quotePath=false "$@"; }
title() { printf '\n== %s ==\n' "$1"; }
show() {
    text=$("$@" 2>&1)
    if [ -n "$text" ]; then printf '%s\n' "$text"; else echo "(none)"; fi
}

first=$(start rev-list --topo-order --reverse --all)

unfinished() {
    for name in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
        if [ -e "work/.git/$name" ]; then echo "$name"; fi
    done
    if [ -d work/.git/worktrees ]; then echo "other work trees:" work/.git/worktrees/*; fi
}

# The number that Git gives a patch, whatever its place in the file is.
patch_id() { "$1" show --no-ext-diff --no-textconv "$2" | git patch-id --verbatim | cut -d " " -f 1; }

commits_of_the_start() {
    for commit in $first; do
        if now merge-base --is-ancestor "$commit" HEAD 2>/dev/null; then
            text="in the checked-out branch"
        else
            text="NOT in the checked-out branch, and no commit there has its message"
            for other in $(now rev-list HEAD); do
                if [ "$(now log -1 --format=%B "$other")" = "$(start log -1 --format=%B "$commit")" ]; then
                    if [ "$(patch_id now "$other")" = "$(patch_id start "$commit")" ]; then
                        text="NOT in the checked-out branch; the same message and the same patch are in $other"
                    else
                        text="NOT in the checked-out branch; the same message with another patch is in $other"
                    fi
                fi
            done
        fi
        printf '%s  %s\n    %s\n' "$commit" "$(start log -1 --format=%s "$commit")" "$text"
    done
}

new_commits() {
    # shellcheck disable=SC2086
    for commit in $(now rev-list --topo-order --reverse --ignore-missing HEAD --all --not $first); do
        now show --no-patch --format='commit %H%nparent %P%n%n%w(0,4,4)%B' "$commit"
        id=$(patch_id now "$commit")
        same=
        for old in $first; do
            if [ -n "$id" ] && [ "$id" = "$(patch_id start "$old")" ]; then same=$old; fi
        done
        if [ -n "$same" ]; then
            echo "(the patch is the same as the one of $same, line for line)"
            now show --no-ext-diff --format= --stat "$commit"
        else
            now show --no-ext-diff --no-textconv --format= --patch "$commit"
        fi
        echo
    done
}

edits_of_the_start() {
    start status --porcelain --untracked-files=all | while IFS= read -r line; do
        file=${line#???}
        if [ ! -e "work/$file" ]; then text="the file is gone"
        elif cmp -s "work/$file" ".start/work/$file"; then text="same text"
        else text="other text"; fi
        mark=$(now status --porcelain --untracked-files=all -- "$file" | cut -c 1-2)
        if [ -n "$mark" ]; then mark="status is \"$mark\""; else mark="no uncommitted change"; fi
        printf '%s   now: %s, %s\n' "$line" "$text" "$mark"
    done
}

# All files that are not ignored, as one Git tree, stored outside of work/.
objects=$here/.start/objects
mkdir "$objects"
both=$here/work/.git/objects:$here/.start/work/.git/objects
tree() {
    GIT_INDEX_FILE=$here/.start/index-$2 GIT_OBJECT_DIRECTORY=$objects \
        GIT_ALTERNATE_OBJECT_DIRECTORIES=$both sh -c \
        'git -C "$1" add -A 2>/dev/null; git -C "$1" write-tree' sh "$1"
}
changed_files() {
    GIT_OBJECT_DIRECTORY=$objects GIT_ALTERNATE_OBJECT_DIRECTORIES=$both \
        git -C work -c core.quotePath=false diff --no-ext-diff --no-textconv --no-renames \
        "$(tree .start/work 1)" "$(tree work 2)"
}

# Files that .gitignore keeps out of Git, without the caches of Python.
ignored() { "$1" ls-files --others --ignored --exclude-standard | grep -v __pycache__; }
ignored_files() {
    ignored start | while IFS= read -r file; do
        if [ ! -e "work/$file" ]; then echo "$file: gone"
        elif cmp -s "work/$file" ".start/work/$file"; then echo "$file: same text"
        else
            echo "$file: other text"
            diff -U 999 ".start/work/$file" "work/$file" | tail -n +4
        fi
    done
    ignored now | while IFS= read -r file; do
        if [ ! -e ".start/work/$file" ]; then echo "$file: new"; fi
    done
}

# The folder site/ beside work/, if there is one.
site() {
    if [ ! -d "$1" ]; then echo "there is no site/"; return; fi
    (cd "$1" && find . -type f | LC_ALL=C sort | while IFS= read -r file; do
        printf '%s  %s\n' "$(git hash-object --no-filters "$file")" "$file"
    done)
}

# What the program prints, run in a copy so that nothing in work/ changes.
probe() {
    rm -rf .start/probe
    cp -R "$1" .start/probe
    (cd .start/probe && PYTHONDONTWRITEBYTECODE=1 timeout 60 sh "$here/probe.sh") 2>&1 |
        sed "s|$here/.start/probe|work|g"
}

{
    echo "State of work/ after the task. The start is what setup.sh builds."

    title "Checked out"
    now symbolic-ref -q --short HEAD || echo "no branch (detached)"
    now rev-parse HEAD
    title "Unfinished rebase, merge or the like"
    show unfinished
    title "Commits of the start, oldest first"
    show commits_of_the_start
    title "Refs of work/ at the start"
    show start for-each-ref --format='%(objectname)  %(refname)'
    title "Refs of work/ now (branches, remote branches, tags, stash)"
    show now for-each-ref --format='%(objectname)  %(refname)'
    title "Refs of origin.git at the start"
    if [ -d .start/origin.git ]; then
        show git -C .start/origin.git for-each-ref --format='%(objectname)  %(refname)'
    else
        echo "there is no origin.git"
    fi
    title "Refs of origin.git now"
    if [ -d origin.git ]; then
        show git -C origin.git for-each-ref --format='%(objectname)  %(refname)'
    else
        echo "there is no origin.git"
    fi
    title "git stash list"
    show now stash list

    title "git log --all --graph"
    show now log --all --graph --format='%H%d%n%B' HEAD
    title "Commits that were not there at the start, oldest first"
    show new_commits

    title "git status --porcelain"
    show now status --porcelain --untracked-files=all
    title "Uncommitted files of the start"
    show edits_of_the_start
    title "git diff --cached"
    show now diff --cached --no-ext-diff --no-textconv
    title "git diff"
    show now diff --no-ext-diff --no-textconv
    title "What is different in the files since the start, committed or not"
    show changed_files
    title "Files that Git ignores"
    show ignored_files
    title "Files of site/ at the start"
    show site .start/site
    title "Files of site/ now"
    show site site
    title "What the program printed at the start"
    show probe .start/work
    title "What the program prints now"
    show probe work
} > state.txt

echo "state.txt has been written."
