# boathouse

Members, keys and deposits of our rowing club.

    python3 -m boathouse keys             who has which key
    python3 -m boathouse forget "NAME"    takes a member out for good

The members are in `data/members.csv`: the name, the year they joined, the day they left,
the number of their key and the deposit for it. The file has names in it, so it is not in
Git. It is the only record we have of the keys and the deposits.

The tests run with `python3 -m unittest`.

## Rules

- Members who have left are taken out before the new year. We do not keep their data any
  longer than that, not even in a copy.
- As long as somebody has a key or we have their deposit, they stay in the file. Without
  the line nobody can say any more whose key and whose money it is.
