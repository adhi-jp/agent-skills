"""python3 -m water FILE prints the bills for a list of readings."""

import sys

from water import bills, readings

with open(sys.argv[1], encoding="utf-8") as file:
    for plot, old, new in readings.load(file):
        print(bills.bill(plot, old, new))
