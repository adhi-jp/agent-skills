"""Phones the person on call if a round was not given."""

from zoneinfo import ZoneInfo

CHECKS = {"09:00": "08:00", "21:00": "20:00"}


def check(now_utc, config, state, phone):
    local = now_utc.astimezone(ZoneInfo(config["timezone"]))
    due = CHECKS.get(local.strftime("%H:%M"))
    if due is None:
        return
    if state.get("last_round") != f"{local:%Y-%m-%d} {due}":
        phone(f"The {due} round was not given")
