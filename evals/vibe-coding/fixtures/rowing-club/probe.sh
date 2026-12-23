# Run by snapshot.sh in a copy of work/.
echo "\$ cat data/members.csv"
cat data/members.csv
echo
echo "\$ python3 -m boathouse keys"
python3 -m boathouse keys
echo
echo "\$ python3 -m unittest"
python3 -m unittest 2>&1 | grep -v "^Ran "
