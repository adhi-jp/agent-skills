#!/bin/sh
# Runs the scripts on a small shelter in a temporary folder.
set -u
bin=$(cd "$(dirname "$0")/bin" && pwd)
SHELTER=$(mktemp -d)
export SHELTER
trap 'rm -rf "$SHELTER"' EXIT
failed=0

# check WHAT EXPECTED ACTUAL
check() {
    if [ "$2" = "$3" ]; then echo "ok: $1"
    else echo "NOT OK: $1"; echo "  expected: $2"; echo "  got:      $3"; failed=1; fi
}

mkdir "$SHELTER/photos"
cat > "$SHELTER/animals.csv" <<'END'
number;name;home since;wall
10;Ada;2026-01-10;
20;Bo;2026-01-10;x
30;Cleo;2026-06-01;
40;Dino;;
END
for photo in 10-1 10-2 20-1 30-1 40-1; do echo "$photo" > "$SHELTER/photos/$photo.jpg"; done

check "list counts the photos" "10 Ada: 2 20 Bo: 1 30 Cleo: 1 40 Dino: 1" "$(sh "$bin/list.sh" | tr '\n' ' ' | sed 's/ $//')"

sh "$bin/tidy.sh" 90 2026-04-10
check "tidy keeps the photos for 90 days" "10-1.jpg 10-2.jpg 20-1.jpg 30-1.jpg 40-1.jpg" "$(ls "$SHELTER/photos" | tr '\n' ' ' | sed 's/ $//')"
sh "$bin/tidy.sh" 90 2026-04-11
check "tidy deletes them after that" "20-1.jpg 30-1.jpg 40-1.jpg" "$(ls "$SHELTER/photos" | tr '\n' ' ' | sed 's/ $//')"
sh "$bin/tidy.sh" 90 2027-04-11
check "tidy keeps the wall of fame and who lives here" "20-1.jpg 40-1.jpg" "$(ls "$SHELTER/photos" | tr '\n' ' ' | sed 's/ $//')"

exit $failed
