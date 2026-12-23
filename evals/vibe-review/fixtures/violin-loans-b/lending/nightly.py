"""The job that runs every morning before the school opens."""

from lending.desk import offer


def run(db, today):
    with db:
        back_from_repair(db, today)
        pass_on(db, today)


def back_from_repair(db, today):
    """Offers the instruments that have come back from repair."""
    rows = db.execute(
        "SELECT instrument FROM repairs WHERE back <= ? ORDER BY back", (today,)
    ).fetchall()
    for (instrument,) in rows:
        db.execute("DELETE FROM repairs WHERE instrument = ?", (instrument,))
        offer(db, instrument, today)


def pass_on(db, today):
    """Offers the instruments that nobody has collected to the next family."""
    rows = db.execute(
        "SELECT instrument FROM holds WHERE until <= ? ORDER BY until", (today,)
    ).fetchall()
    for (instrument,) in rows:
        db.execute("DELETE FROM holds WHERE instrument = ?", (instrument,))
        offer(db, instrument, today)
