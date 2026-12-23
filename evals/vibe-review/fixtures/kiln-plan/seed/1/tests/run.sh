#!/bin/sh
# Builds and runs every tests/test_*.c.
set -e
cd "$(dirname "$0")/.."
mkdir -p build
parts=$(ls src/*.c | grep -v main.c)
for test in tests/test_*.c; do
    name=$(basename "$test" .c)
    cc -std=c99 -Wall -Wextra -Isrc -o "build/$name" "$test" $parts
    "build/$name"
    echo "$name: ok"
done
