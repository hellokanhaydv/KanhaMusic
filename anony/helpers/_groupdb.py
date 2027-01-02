# Storage for the group tools: protection switches, warnings, admin log,
# message counts and the names the bot has seen people use.


from datetime import datetime, timedelta, timezone

from anony import db

IST = timezone(timedelta(hours=5, minutes=30))
DEFAULTS = {"antispam": False, "antiflood": False, "antiraid": False, "flood_limit": 6}
HISTORY_SIZE = 20

_settings: dict[int, dict] = {}
_names: dict[int, tuple[str, str]] = {}


def now() -> datetime:
    return datetime.now(IST)


async def settings(chat_id: int) -> dict:
    if chat_id not in _settings:
        doc = await db.db.protection.find_one({"_id": chat_id}) or {}
        _settings.setdefault(chat_id, {k: doc.get(k, v) for k, v in DEFAULTS.items()})
    return _settings[chat_id]


async def set_setting(chat_id: int, key: str, value) -> None:
    (await settings(chat_id))[key] = value
    await db.db.protection.update_one(
        {"_id": chat_id}, {"$set": {key: value}}, upsert=True
    )


# WARNINGS
async def warns(chat_id: int, user_id: int) -> int:
    doc = await db.db.warns.find_one({"_id": f"{chat_id}:{user_id}"}) or {}
    return doc.get("n", 0)


async def set_warns(chat_id: int, user_id: int, count: int) -> None:
    await db.db.warns.update_one(
        {"_id": f"{chat_id}:{user_id}"}, {"$set": {"n": max(count, 0)}}, upsert=True
    )


# ADMIN LOG
async def log(chat_id: int, admin: str, action: str, target: str = "") -> None:
    await db.db.adminlog.insert_one(
        {"chat": chat_id, "at": now().strftime("%d %b %H:%M"),
         "admin": admin, "action": action, "target": target}
    )


async def recent_logs(chat_id: int, limit: int = 10) -> list[dict]:
    cursor = db.db.adminlog.find({"chat": chat_id}).sort("_id", -1).limit(limit)
    return [doc async for doc in cursor]


# MESSAGE COUNTS
def _since(days: int) -> str:
    return (now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")


async def count_message(chat_id: int, user_id: int, name: str) -> None:
    day = now().strftime("%Y-%m-%d")
    await db.db.gstats.update_one(
        {"_id": f"{chat_id}:{day}:{user_id}"},
        {"$inc": {"n": 1},
         "$set": {"chat": chat_id, "day": day, "user": user_id, "name": name}},
        upsert=True,
    )


async def top_chatters(chat_id: int, days: int) -> tuple[int, int, list[dict]]:
    """Messages, active members and the ten busiest of the last `days` days."""
    cursor = await db.db.gstats.aggregate(
        [
            {"$match": {"chat": chat_id, "day": {"$gte": _since(days)}}},
            {"$group": {"_id": "$user", "n": {"$sum": "$n"}, "name": {"$last": "$name"}}},
            {"$sort": {"n": -1}},
        ]
    )
    rows = [row async for row in cursor]
    return sum(r["n"] for r in rows), len(rows), rows[:10]


# NAME HISTORY
async def see_user(user_id: int, name: str, username: str) -> None:
    """Remember a name or username the first time the bot sees it."""
    if _names.get(user_id) == (name, username):
        return
    doc = await db.db.userhistory.find_one({"_id": user_id}) or {}
    last = (doc.get("entries") or [{}])[-1]
    if (last.get("name"), last.get("username")) != (name, username):
        entry = {"name": name, "username": username, "at": now().strftime("%d %b %Y")}
        await db.db.userhistory.update_one(
            {"_id": user_id},
            {"$push": {"entries": {"$each": [entry], "$slice": -HISTORY_SIZE}}},
            upsert=True,
        )
    if len(_names) > 50000:
        _names.clear()
    _names[user_id] = (name, username)


async def history(user_id: int) -> list[dict]:
    doc = await db.db.userhistory.find_one({"_id": user_id}) or {}
    return doc.get("entries", [])
