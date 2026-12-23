"""The list of the meter readings, one line for each plot."""


def parse(line):
    """`17 412 431` is plot 17, last year 412 and this year 431."""
    plot, old, new = line.split()
    return int(plot), int(old), int(new)


def load(lines):
    return [parse(line) for line in lines if line.strip()]
