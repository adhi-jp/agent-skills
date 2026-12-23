#!/bin/sh
# list.sh: how many photos there are of each animal.
set -eu
cd "${SHELTER:-$(dirname "$0")/..}"
tail -n +2 animals.csv | while IFS=';' read -r number name home wall; do
    printf '%s %s: %s\n' "$number" "$name" "$(ls photos | grep -c "^$number-")"
done
