# Run by snapshot.sh in a copy of work/ with a copy of photos/.
ls photos > ../photos-before
echo "\$ sh bin/tidy.sh 90 2026-12-20    (in a copy)"
SHELTER=$PWD sh bin/tidy.sh 90 2026-12-20
ls photos > ../photos-after
echo "photos that this deletes:"
diff ../photos-before ../photos-after | sed -n 's/^< /    /p'
echo "photos that are left:"
sed 's/^/    /' ../photos-after
echo
echo "\$ sh test.sh"
sh test.sh
