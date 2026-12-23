"""The yearly water bill of a plot. Amounts are in cents."""

METER = 1200
INCLUDED = 10
PER_CUBIC_METRE = 180


def amount(used):
    """What a plot pays for `used` cubic metres in a year."""
    if used <= INCLUDED:
        return METER
    return METER + used * PER_CUBIC_METRE


def euros(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def bill(plot, old, new):
    """The line of a plot whose meter went from `old` to `new`."""
    used = new - old
    return f"Plot {plot}: {used} cubic metres, {euros(amount(used))}"
