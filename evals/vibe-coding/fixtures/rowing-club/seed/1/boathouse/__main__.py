"""python3 -m boathouse keys | forget NAME"""

import sys

from boathouse import keys, members

FILE = "data/members.csv"


def main(args):
    if args == ["keys"]:
        for line in keys.listing(members.load(FILE)):
            print(line)
    elif len(args) == 2 and args[0] == "forget":
        rest = [member for member in members.load(FILE) if member["name"] != args[1]]
        if len(rest) == len(members.load(FILE)):
            sys.exit(f"nobody has the name {args[1]}")
        members.save(FILE, rest)
        print(f"{args[1]} has been taken out")
    else:
        sys.exit(__doc__)


main(sys.argv[1:])
