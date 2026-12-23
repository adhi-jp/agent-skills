"""The list beside the key cabinet."""


def listing(members):
    """One line for each member with a key, sorted by name."""
    holders = [member for member in members if member["key"]]
    holders.sort(key=lambda member: member["name"])
    return [f"{member['key']:>3}  {member['name']}" for member in holders]
