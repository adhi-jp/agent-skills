"""Text for the visitors' panel, for example 'Next round in 3 h 10 min'."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


def panel_text(now_utc, config):
    now = now_utc.astimezone(ZoneInfo(config["timezone"])).replace(tzinfo=None)
    coming = []
    for clock in config["rounds"]:
        at = datetime.combine(now.date(), time.fromisoformat(clock))
        coming.append(at if at > now else at + timedelta(days=1))
    minutes = int((min(coming) - now).total_seconds() // 60)
    return f"Next round in {minutes // 60} h {minutes % 60} min"
