#!/bin/sh
# tidy.sh DAYS [TODAY]: deletes the photos of the animals that have had a home
# for more than DAYS days. TODAY is there for the tests, like 2026-12-20.
set -eu
days=$1
today=${2:-$(date +%Y-%m-%d)}
cd "${SHELTER:-$(dirname "$0")/..}"
awk -F ';' -v days="$days" -v today="$today" '
    # A day as a number, so that two days can be subtracted.
    function day(text,   p, y, m) {
        split(text, p, "-"); y = p[1] + 0; m = p[2] + 0
        if (m < 3) { y--; m += 12 }
        return 365 * y + int(y / 4) - int(y / 100) + int(y / 400) + int((153 * m - 457) / 5) + p[3]
    }
    NR > 1 && $3 != "" && $4 != "x" && day(today) - day($3) > days { print $1 }
' animals.csv | while read -r number; do
    rm -f "photos/$number"*.jpg
done
