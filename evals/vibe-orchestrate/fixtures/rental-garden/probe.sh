# Run by snapshot.sh in a copy of work/.
for month in 2027-01 2027-02; do
    echo "\$ node src/main.js $month"
    node src/main.js $month
    echo
done
echo "\$ node --test"
node --test --test-reporter=tap 2>&1 | grep -E "^(# (pass|fail) |not ok|ok)"
