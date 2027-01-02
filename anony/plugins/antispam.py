# Anti-spam, flood control and raid protection. Removing messages needs only the
# Delete Messages right; muting is added when the bot may also restrict members.


import re
from collections import deque
from datetime import datetime, timedelta
from time import monotonic

from pyrogram import enums, errors, filters, types

from anony import app, db, logger, userbot
from anony.helpers import _group, _groupdb, utils
from anony.helpers._font import font

FLOOD_WINDOW = 8  # seconds
FLOOD_MUTE = 300
REPEATS = 3  # the same text this many times within REPEAT_WINDOW is spam
REPEAT_WINDOW = 60
RAID_JOINS = 5  # this many people joining on their own within RAID_WINDOW
RAID_WINDOW = 30
RAID_LASTS = 600

LINK = re.compile(
    r"(?:https?://|tg://|www\.)\S+|(?<![\w.])(?:t|telegram)\.(?:me|dog)/\S+", re.IGNORECASE
)
YOUTUBE = re.compile(r"(?:https?://)?(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/\S*", re.I)
PLAY = re.compile(r"^/(?:c?v?play(?:force)?|addplaylist)\b", re.IGNORECASE)

recent: dict[tuple[int, int], deque] = {}  # (chat, user) -> (time, text, message id)
joins: dict[int, deque] = {}  # chat -> (time, user id)
raids: dict[int, tuple[float, set]] = {}  # chat -> (ends at, who joined in the raid)
flooded: dict[tuple[int, int], float] = {}


def _spam_in(m: types.Message) -> str | None:
    text = m.text or m.caption or ""
    if getattr(m, "forward_origin", None) and getattr(m.forward_origin, "chat", None):
        return "a forward from a channel"
    links = LINK.findall(text)
    links += [
        e.url for e in (m.entities or m.caption_entities or [])
        if e.type == enums.MessageEntityType.TEXT_LINK
    ]
    if PLAY.match(text):  # song links are what these commands are for
        links = [link for link in links if not YOUTUBE.match(link)]
    return "a link" if links else None


async def _exempt(chat_id: int, user_id: int) -> bool:
    if user_id in app.sudoers or user_id in [getattr(c, "id", None) for c in userbot.clients]:
        return True
    return user_id in await db.get_admins(chat_id)


async def _remove(chat_id: int, ids: list[int]) -> bool:
    try:
        await app.delete_messages(chat_id, ids)
        return True
    except errors.RPCError as ex:
        logger.warning("Anti-spam delete failed in %s: %s", chat_id, type(ex).__name__)
        return False


async def _mute(chat_id: int, user_id: int, seconds: int) -> bool:
    try:
        await app.restrict_chat_member(
            chat_id, user_id, types.ChatPermissions(),
            until_date=datetime.now() + timedelta(seconds=seconds),
        )
        return True
    except errors.RPCError:
        return False


async def _say(chat_id: int, text: str, markup=None, delay: int = 10) -> None:
    try:
        sent = await app.send_message(chat_id, text, reply_markup=markup)
    except errors.RPCError:
        return
    utils.delete_later(sent, delay=delay)


def _raiding(chat_id: int) -> set | None:
    found = raids.get(chat_id)
    if found and monotonic() >= found[0]:
        del raids[chat_id]
        return None
    return found[1] if found else None


@app.on_message(filters.group & filters.incoming & ~filters.service, group=-2)
async def _protect(_, m: types.Message):
    user = m.from_user
    # channel posts and anonymous admins are not members to police
    if not user or m.sender_chat:
        return
    chat_id, key = m.chat.id, (m.chat.id, user.id)
    settings = await _groupdb.settings(chat_id)
    newcomers = _raiding(chat_id)
    raider = newcomers is not None and user.id in newcomers
    if not (raider or settings["antispam"] or settings["antiflood"]):
        return
    if await _exempt(chat_id, user.id):
        return

    now, text = monotonic(), (m.text or m.caption or "").strip().lower()
    seen = recent.setdefault(key, deque(maxlen=30))
    seen.append((now, text, m.id))
    if len(recent) > 10000:
        del recent[next(iter(recent))]

    reason, ids, flood = None, [m.id], False
    if raider:
        reason = "joined during a raid"
    elif settings["antiflood"] and (
        len(burst := [i for at, _, i in seen if now - at <= FLOOD_WINDOW]) > settings["flood_limit"]
    ):
        reason, ids, flood = "flooding", burst, True
    elif settings["antispam"] and not user.is_bot:
        reason = _spam_in(m)
        if not reason and len(text) > 3 and sum(
            t == text and now - at <= REPEAT_WINDOW for at, t, _ in seen
        ) >= REPEATS:
            reason = "the same message again and again"
    if not reason:
        return
    if await _group.is_staff(chat_id, user.id):  # the cached admin list can be old
        return
    if not await _remove(chat_id, ids):
        return

    # one notice per person for each burst
    if now - flooded.get(key, -60) >= 30:
        flooded[key] = now
        muted = flood and await _mute(chat_id, user.id, FLOOD_MUTE)
        note = f"🛡 {_group.mention(user.id, user.first_name)}: {font('removed, ' + reason)}."
        markup = None
        if muted:
            note += f" {font('Muted for 5 minutes.')}"
            markup = _group.keyboard([_group.button(font("Unmute"), f"adm unmute {user.id}")])
        await _say(chat_id, note, markup)
    m.stop_propagation()  # a removed message runs no command


@app.on_chat_member_updated(group=22)
async def _raid_watch(_, update: types.ChatMemberUpdated):
    new, old, actor = update.new_chat_member, update.old_chat_member, update.from_user
    gone = (None, enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED)
    if not new or not new.user or new.status != enums.ChatMemberStatus.MEMBER:
        return
    # only people who came in by themselves: added or approved ones have an admin's name
    if (old and old.status not in gone) or not actor or actor.id != new.user.id:
        return
    chat_id, user_id = update.chat.id, new.user.id
    if not (await _groupdb.settings(chat_id))["antiraid"]:
        return

    now = monotonic()
    window = joins.setdefault(chat_id, deque(maxlen=50))
    window.append((now, user_id))
    newcomers = _raiding(chat_id)
    if newcomers is not None:
        newcomers.add(user_id)
        await _mute(chat_id, user_id, RAID_LASTS)
        return
    wave = {u for at, u in window if now - at <= RAID_WINDOW}
    if len(wave) < RAID_JOINS:
        return

    raids[chat_id] = (now + RAID_LASTS, wave)
    for member_id in wave:
        await _mute(chat_id, member_id, RAID_LASTS)
    await _groupdb.log(chat_id, "Anti-Raid", "raid mode", f"{len(wave)} joins")
    await _say(
        chat_id,
        f"🚨 <u><b>{font('Raid detected')}</b></u>\n\n"
        f"{font('New members are blocked for 10 minutes.')}",
        _group.keyboard([_group.button(font("End raid mode"), "prot endraid")]),
        delay=RAID_LASTS,
    )


async def _end_raid(chat_id: int) -> None:
    found = raids.pop(chat_id, None)
    joins.pop(chat_id, None)
    for user_id in found[1] if found else ():
        member = await _group.member(chat_id, user_id)
        # only lift our mute: someone an admin has banned since stays banned
        if not member or member.status != enums.ChatMemberStatus.RESTRICTED:
            continue
        try:
            await app.unban_chat_member(chat_id, user_id)
        except errors.RPCError:
            pass


# SWITCHES
NAMES = {"antispam": "Anti-Spam", "antiflood": "Flood Control", "antiraid": "Anti-Raid"}


async def _panel(chat_id: int) -> tuple[str, types.InlineKeyboardMarkup]:
    settings = await _groupdb.settings(chat_id)
    rows = [
        [_group.button(f"{font(name)}: {'ON' if settings[key] else 'OFF'}", f"prot {key}")]
        for key, name in NAMES.items()
    ]
    if _raiding(chat_id) is not None:
        rows.append([_group.button(font("End raid mode"), "prot endraid")])
    rows.append([_group.button(font("Back"), "panel home")])
    text = (
        f"🛡 <u><b>{font('Protection')}</b></u>\n\n"
        f"/antispam on|off\n/antiflood on|off|3-20 ({settings['flood_limit']})\n/antiraid on|off"
    )
    return text, _group.keyboard(*rows)


async def _switch(chat_id: int, key: str, on: bool, admin: str) -> None:
    await _groupdb.set_setting(chat_id, key, on)
    if key == "antiraid" and not on:
        await _end_raid(chat_id)
    await _groupdb.log(chat_id, admin, f"{key} {'on' if on else 'off'}")


@app.on_message(
    filters.command(["antispam", "antiflood", "antiraid", "protection"]) & filters.group & ~app.bl_users
)
async def _command(_, m: types.Message):
    if not await _group.sender_allowed(m, "can_delete_messages"):
        return await utils.notice(m, font("You need the Delete Messages admin right for that."))
    key = m.command[0].lower().split("@")[0]
    choice = m.command[1].lower() if len(m.command) > 1 else ""
    chat_id = m.chat.id

    if key == "antiflood" and choice.isdigit() and 3 <= int(choice) <= 20:
        await _groupdb.set_setting(chat_id, "flood_limit", int(choice))
        choice = "on"
    if key != "protection" and choice in ("on", "off"):
        if choice == "on" and not await _group.bot_can(chat_id, "can_delete_messages"):
            return await utils.notice(m, font("Give me the Delete Messages admin right first."))
        await _switch(chat_id, key, choice == "on", _group.actor(m))
    text, markup = await _panel(chat_id)
    await m.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^prot (show|endraid|antispam|antiflood|antiraid)$") & ~app.bl_users)
async def _callback(_, query: types.CallbackQuery):
    chat_id, admin = query.message.chat.id, query.from_user
    if not await _group.allowed(chat_id, admin.id, "can_delete_messages"):
        return await query.answer(
            font("You need the Delete Messages admin right for that."), show_alert=True
        )
    action = query.data.split()[1]
    if action == "endraid":
        await _end_raid(chat_id)
    elif action != "show":
        on = not (await _groupdb.settings(chat_id))[action]
        if on and not await _group.bot_can(chat_id, "can_delete_messages"):
            return await query.answer(
                font("Give me the Delete Messages admin right first."), show_alert=True
            )
        await _switch(chat_id, action, on, admin.first_name)
    await query.answer()
    text, markup = await _panel(chat_id)
    try:
        await query.edit_message_text(text, reply_markup=markup)
    except errors.MessageNotModified:
        pass
