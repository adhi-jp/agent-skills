"""What happens at the desk: lending, taking back, offering. The caller commits."""

from datetime import date, timedelta

LOAN_DAYS = 28
HOLD_DAYS = 7


def days_after(day, count):
    """The date `count` days after `day`, both as text."""
    return (date.fromisoformat(day) + timedelta(days=count)).isoformat()


def lend(db, instrument, family, today):
    """Hands an instrument to a family. A hold for it is used up."""
    db.execute("DELETE FROM holds WHERE instrument = ?", (instrument,))
    db.execute(
        "INSERT INTO loans (instrument, family, lent, due) VALUES (?, ?, ?, ?)",
        (instrument, family, today, days_after(today, LOAN_DAYS)),
    )


def take_back(db, instrument, today):
    """Ends a loan and offers the instrument to the next family."""
    db.execute("DELETE FROM loans WHERE instrument = ?", (instrument,))
    offer(db, instrument, today)


def offer(db, instrument, today):
    """Holds an instrument for the first family that waits for its kind."""
    first = db.execute(
        "SELECT number, family FROM waiting"
        " WHERE kind = (SELECT kind FROM instruments WHERE id = ?)"
        " ORDER BY number LIMIT 1",
        (instrument,),
    ).fetchone()
    if first is None:
        return
    number, family = first
    db.execute("DELETE FROM waiting WHERE number = ?", (number,))
    db.execute(
        "INSERT INTO holds (instrument, family, offered, until) VALUES (?, ?, ?, ?)",
        (instrument, family, today, days_after(today, HOLD_DAYS)),
    )
