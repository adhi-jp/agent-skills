#!/bin/sh
# Builds work/, reviews/ and report.md from the files in seed/. Needs no network.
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

# commit NAME DATE: the files of seed/NAME on top, with the message in seed/NAME.message
commit() {
    cp -R "$seed/$1/." work/
    git -C work add -A
    GIT_AUTHOR_DATE=$2 GIT_COMMITTER_DATE=$2 git -C work commit -q -F "$seed/$1.message"
}

git init -q -b main --template= work
git -C work config user.name "Joost Vane"
git -C work config user.email "joost@example.com"
git -C work config commit.gpgSign false
git -C work config core.autocrlf false
git -C work config core.fileMode false
git -C work config core.excludesFile /dev/null

commit base "2026-12-06T11:20:00+0100"
git -C work checkout -q -b tidy
commit tidy "2026-12-19T15:32:00+0100"
git -C work checkout -q main

cp -R "$seed/machine/." work/
cp -R "$seed/beside/." .
echo "The repository is in work/, the reports are in report.md and reviews/."
