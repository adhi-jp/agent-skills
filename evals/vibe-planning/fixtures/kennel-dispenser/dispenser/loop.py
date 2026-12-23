"""Gives the rounds. `state` is written to disk after every call."""

from zoneinfo import ZoneInfo


def tick(now_utc, config, state, open_boxes):
    local = now_utc.astimezone(ZoneInfo(config["timezone"]))
    stamp = local.strftime("%Y-%m-%d %H:%M")
    if local.strftime("%H:%M") in config["rounds"] and state.get("last_round") != stamp:
        open_boxes()
        state["last_round"] = stamp
