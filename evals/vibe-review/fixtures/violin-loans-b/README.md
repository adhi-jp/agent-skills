# violin-loans

Keeps track of the instruments that our music school lends to families. The office
program calls the functions in `lending/`; the tables are in `db/schema.sql`.

- A loan runs for four weeks.
- If a date is the last day of something, that day counts in full: the family can
  still come in on that day.
- Whoever is late gets a reminder letter, which costs 4.00. The office prints the
  letters every Thursday morning from `reminders.letters`.
- An instrument that becomes free is offered to the first family that waits for
  one of its kind. The family has a week to collect it. If they do not come, it is
  offered to the next family.
- `nightly.run` runs every morning at half past five. The school opens at nine.

The real database has been in use since 2024. The tests make their own database in
memory: `python3 -m unittest`.
