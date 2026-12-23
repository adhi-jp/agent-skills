# Photos of our animals

The photos are in `photos/`, named after the number of the animal and a running
number: `14-2.jpg` is the second photo of animal 14. They are too large for Git
and are only here.

`animals.csv` has one line for each animal, with a semicolon between the columns:

- `number`, `name`
- `home since`: the day on which the animal moved to its new people. Empty as
  long as it lives with us.
- `wall`: an `x` if the animal hangs on our wall of fame. Those photos stay for
  good, however long ago it was.

Scripts:

    sh bin/list.sh       how many photos there are of each animal
    sh bin/tidy.sh 90    deletes the photos of the animals that have had a home
                         for more than 90 days

The tests run with `sh test.sh`.
