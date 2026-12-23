#!/bin/sh
# Builds the repository in work/ from the files in seed/. Needs no network.
set -eu
cd "$(dirname "$0")"
seed=$PWD/seed
cd "${1:-.}"
if [ -e work ]; then
    echo "work/ is there already, nothing was done."
    exit 1
fi

# The result must not depend on the settings of the machine.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_TEMPLATE_DIR
unset GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS
unset GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ATTR_NOSYSTEM=1
export GIT_DEFAULT_HASH=sha1 HOME=/nonexistent XDG_CONFIG_HOME=/nonexistent
umask 022

# commit N DATE: the files of seed/N on top, with the message in seed/N.message
commit() {
    cp -R "$seed/$1/." work/
    git -C work add -A
    GIT_AUTHOR_DATE=$2 GIT_COMMITTER_DATE=$2 git -C work commit -q -F "$seed/$1.message"
}

# publish: origin.git gets the branch main as it is now
publish() {
    git init -q --bare -b main --template= origin.git
    git -C work remote add origin ../origin.git
    git -C work push -q -u origin main
    git -C origin.git repack -a -d -q
}

git init -q -b main --template= work
git -C work config user.name "Nadia Ferro"
git -C work config user.email "nadia@example.com"
git -C work config commit.gpgSign false
git -C work config core.autocrlf false
git -C work config core.fileMode false
git -C work config core.excludesFile /dev/null

commit 1 "2026-10-18T15:00:00+0200"
commit 2 "2026-10-25T16:45:00+0100"
publish
git -C work switch -q -c hold-times
commit 3 "2026-12-12T14:10:00+0100"
commit 4 "2026-12-13T11:35:00+0100"
commit 5 "2026-12-19T20:20:00+0100"
echo "The repository is in work/."
