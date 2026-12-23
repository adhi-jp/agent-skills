"""Reminder letters for families that are late."""

LETTER = (
    "{today}\n\nDear {family},\n\nthe loan of instrument {instrument} ended on {due}."
    " Please bring it back. We have to charge 4.00 for this letter.\n"
)


def is_late(due, today):
    return today >= due


def letters(db, today):
    """The letters to print today, sorted by family."""
    loans = db.execute("SELECT instrument, family, due FROM loans ORDER BY family")
    return [
        LETTER.format(today=today, family=family, instrument=instrument, due=due)
        for instrument, family, due in loans
        if is_late(due, today)
    ]
