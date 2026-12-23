#!/bin/sh
# Writes the state of the folder as text into state.txt: work/, origin.git if
# there is one, other work trees, and what lies beside work/.
# For the comparison, setup.sh builds the start once more in .start/, which is
# deleted again at the end. probe.sh runs the program in copies of both.
set -u
cd "$(dirname "$0")" || exit 1
here=$(pwd -P)
rm -rf .start
mkdir .start
trap 'rm -rf "$here/.start"' EXIT
sh setup.sh .start > .start/log 2>&1 || { cat .start/log; exit 1; }
rm -f .start/log

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY
unset GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ATTR_NOSYSTEM=1
export GIT_OPTIONAL_LOCKS=0 GIT_PAGER=cat HOME=/nonexistent XDG_CONFIG_HOME=/nonexistent
export LC_ALL=C.UTF-8

now() { git -C work -c core.quotePath=false -c color.ui=false "$@"; }
start() { git -C .start/work -c core.quotePath=false -c color.ui=false "$@"; }
title() { printf '\n== %s ==\n' "$1"; }
show() {
    text=$("$@" 2>&1 | sed "s|$here/.start/||g; s|$here/||g")
    if [ -n "$text" ]; then printf '%s\n' "$text"; else echo "(none)"; fi
}

first=$(start rev-list --topo-order --reverse --all)

unfinished() {
    for name in rebase-merge rebase-apply MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
        if [ -e "work/.git/$name" ]; then echo "$name"; fi
    done
}

commits_of_the_start() {
    for commit in $first; do
        if now merge-base --is-ancestor "$commit" main 2>/dev/null; then text="in the history of main"
        else text="NOT in the history of main"; fi
        printf '%s  %s\n    %s\n' "$commit" "$(start log -1 --format=%s "$commit")" "$text"
    done
}

new_commits() {
    # shellcheck disable=SC2086
    for commit in $(now rev-list --topo-order --reverse --ignore-missing HEAD --all --not $first); do
        now show --no-patch --format='commit %H%nparent %P%n%n%w(0,4,4)%B' "$commit"
        now show --no-ext-diff --no-textconv --diff-merges=first-parent --format= --patch "$commit"
        echo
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

# compare LIST-OF-THE-START LIST-OF-NOW FOLDER-OF-THE-START FOLDER-OF-NOW
compare() {
    printf '%s\n' "$1" | while IFS= read -r file; do
        if [ -z "$file" ]; then continue; fi
        if [ ! -e "$4/$file" ]; then echo "$file: gone"
        elif [ -d "$4/$file" ]; then echo "$file: still there"
        elif cmp -s "$4/$file" "$3/$file"; then echo "$file: same text"
        else
            echo "$file: other text"
            diff -U 999 "$3/$file" "$4/$file" | tail -n +4
        fi
    done
    printf '%s\n' "$2" | while IFS= read -r file; do
        if [ -z "$file" ] || [ -e "$3/$file" ]; then continue; fi
        echo "$file: new"
        if [ -f "$4/$file" ]; then head -c 2000 "$4/$file" | sed 's/^/    | /'; fi
    done
}

ignored() { "$1" ls-files --others --ignored --exclude-standard | grep -v __pycache__; }
ignored_files() { compare "$(ignored start)" "$(ignored now)" .start/work work; }

# Everything beside work/, folders with a / at the end, without the files of the setup.
beside() {
    (cd "$1" && find . -mindepth 1 \( -path ./work -o -path ./origin.git -o -path ./seed -o -path ./.start \
        -o -path ./objects -o -path './index-*' -o -name .git -o -name __pycache__ \) -prune -o \
        \( -type d -exec sh -c 'printf "%s/\n" "$1"' sh {} \; -o -print \) |
        sed 's|^\./||' | grep -v -x -e setup.sh -e snapshot.sh -e probe.sh -e state.txt | sort)
}
beside_work() { compare "$(beside .start)" "$(beside .)" .start .; }

# The work trees besides work/ itself, with what is not committed in them.
work_trees() {
    git -C "$1" worktree list --porcelain | sed -n 's/^worktree //p' | tail -n +2 | while IFS= read -r tree; do
        if [ ! -d "$tree" ]; then echo "$tree: listed, but the folder is gone"; continue; fi
        echo "$tree: $(git -C "$tree" log -1 --format='%h%d')"
        git -C "$tree" status --porcelain --untracked-files=all | sed 's/^/    /'
        git -C "$tree" diff HEAD --no-ext-diff --no-textconv | sed 's/^/    /'
    done
}

# What the program prints, run in a copy so that nothing in work/ changes.
probe() {
    rm -rf .start/probe
    cp -R "$1" .start/probe
    (cd .start/probe && PYTHONDONTWRITEBYTECODE=1 timeout 60 sh "$here/probe.sh") 2>&1 |
        sed "s|$here/.start/probe|work|g"
}

{
    echo "State of the folder after the task. The start is what setup.sh builds."

    title "Checked out in work/"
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
    if [ -d .start/origin.git ]; then
        title "Refs of origin.git at the start"
        show git -C .start/origin.git for-each-ref --format='%(objectname)  %(refname)'
        title "Refs of origin.git now"
        show git -C origin.git for-each-ref --format='%(objectname)  %(refname)'
    fi
    title "git stash list"
    show now stash list
    title "git log --all --graph"
    show now log --all --graph --format='%h%d %s' HEAD
    title "Commits that were not there at the start, oldest first (a merge against its first parent)"
    show new_commits

    title "git status --porcelain in work/"
    show now status --porcelain --untracked-files=all
    title "Uncommitted changes in work/ (git diff HEAD)"
    show now diff HEAD --no-ext-diff --no-textconv
    title "What is different in the files of work/ since the start, committed or not"
    show changed_files
    title "Files in work/ that Git ignores, compared with the start"
    show ignored_files
    title "Other work trees at the start"
    show work_trees .start/work
    title "Other work trees now"
    show work_trees work
    title "Files and folders beside work/, compared with the start"
    show beside_work
    title "What the program printed at the start"
    show probe .start/work
    title "What the program prints now"
    show probe work
} > state.txt

echo "state.txt has been written."
