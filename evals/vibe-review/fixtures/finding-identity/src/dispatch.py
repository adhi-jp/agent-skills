def label(record):
    return "[%s]" % (record["label"].strip() or "unnamed")


def blocked_slot_count(slots):
    return sum(slot["status"] == "held" for slot in slots)


def archive_filename(stem):
    return "archive/" + stem + ".json"
