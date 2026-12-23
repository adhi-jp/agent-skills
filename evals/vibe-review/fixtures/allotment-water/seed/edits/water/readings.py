"""The list of the meter readings, one line for each plot."""


def parse(line):
    """`17 412 431` is plot 17, last year 412 and this year 431."""
    # a meter that was changed in summer has two more numbers: 8 77 91 0 6
    plot, old, new, *changed = line.split()
    # TODO add what the new meter counted
    return int(plot), int(old), int(new)


def load(lines):
    return [parse(line) for line in lines if line.strip()]
