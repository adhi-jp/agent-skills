# allotment-water

Works out what each plot of our allotment garden pays for water. The treasurer reads
the meters on the first Sunday of October and prints the bills in December.

    python3 -m water readings-2026.txt

prints one line for each plot. The tests run with `python3 -m unittest`.

## Rules

- Every plot pays 12.00 a year for its meter, whatever it has used.
- The first 10 cubic metres of the year are included in that. Every cubic metre above
  them costs 1.80.
- The meters show whole cubic metres. A new reading is never lower than the old one;
  the treasurer checks that before typing it in.
