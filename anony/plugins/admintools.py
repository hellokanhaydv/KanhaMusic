# Admin tools: ban, unban, mute, warn, purge, the admin log and the button panel.


import re
from datetime import datetime, timedelta
from html import escape

from pyrogram import enums, errors, filters, types

from anony import app, db, logger
from anony.helpers import _group, _groupdb, utils
from anony.helpers._font import font

MAX_WARNS = 3
PURGE_LIMIT = 1000
UNITS = {"m": 60, "h": 3600, "d": 86400}
RESTRICT, DELETE = "can_restrict_members", "can_delete_messages"


def _duration(words: list[str]) -> tuple[int, str]:
    """Seconds from a leading 10m / 2h / 1d (0 = for good), and the reason."""
    found = re.fullmatch(r"(\d{1,4})([mhd])", words[0].lower()) if words else None
    if not found:
        return 0, " ".join(words)
    return int(found[1]) * UNITS[found[2]], " ".join(words[1:])


async def _apply(chat_id: int, user_id: int, action: str, seconds: int = 0) -> None:
    if action == "ban":
        await app.ban_chat_member(chat_id, user_id)
    elif action == "mute":
        until = {"until_date": datetime.now() + timedelta(seconds=seconds)} if seconds else {}
        await app.restrict_chat_member(chat_id, user_id, types.ChatPermissions(), **until)
    else:  # unban and unmute both lift every restriction
        if action == "unmute":
            found = await _group.member(chat_id, user_id)
            if found and found.status == enums.ChatMemberStatus.BANNED:
                return  # lifting "restrictions" here would unban them
        await app.unban_chat_member(chat_id, user_id)
    if action == "unmute" and user_id in (await db.get_bio(chat_id))["muted"]:
        await db.set_bio_user(chat_id, "muted", user_id, False)


DONE = {"ban": "🔨 banned", "unban": "✅ unbanned", "mute": "🔇 muted", "unmute": "🔊 unmuted"}
UNDO = {"ban": ("Unban", "unban"), "mute": ("Unmute", "unmute")}


@app.on_message(filters.command(["ban", "unban", "mute", "unmute"]) & filters.group & ~app.bl_users)
async def _moderate(_, m: types.Message):
    action = m.command[0].lower().split("@")[0]
    if not await _group.sender_allowed(m, RESTRICT):
        return await utils.notice(m, font("You need the Restrict Members admin right for that."))
    user_id, name, words = await _group.target(m)
    if not user_id:
        return await utils.notice(m, font("Reply to the user, or give their @username or ID."))
    if action in UNDO and (user_id == app.id or await _group.is_staff(m.chat.id, user_id)):
        return await utils.notice(m, font("I will not do that to an admin."))

    seconds, reason = _duration(words) if action == "mute" else (0, " ".join(words))
    try:
        await _apply(m.chat.id, user_id, action, seconds)
    except errors.RPCError as ex:
        logger.warning("%s failed in %s: %s", action, m.chat.id, type(ex).__name__)
        return await utils.notice(m, font("I could not do that. Give me the Ban Users admin right."))

    await _groupdb.log(m.chat.id, _group.actor(m), action, name or str(user_id))
    text = f"{_group.mention(user_id, name)} — {font(DONE[action])}."
    if reason:
        text += f"\n📝 {escape(reason[:200])}"
    markup = None
    if action in UNDO:
        label, undo = UNDO[action]
        markup = _group.keyboard([_group.button(font(label), f"adm {undo} {user_id}")])
    await m.reply_text(text, reply_markup=markup)


async def _warn(chat_id: int, user_id: int, name: str | None) -> str:
    count = await _groupdb.warns(chat_id, user_id) + 1
    if count < MAX_WARNS:
        await _groupdb.set_warns(chat_id, user_id, count)
        return f"⚠️ {_group.mention(user_id, name)} — {font('warning')} {count}/{MAX_WARNS}."
    try:
        await _apply(chat_id, user_id, "mute", UNITS["d"])
    except errors.RPCError:
        await _groupdb.set_warns(chat_id, user_id, count)
        return (f"⚠️ {_group.mention(user_id, name)} — {count} {font('warnings')}. "
                f"{font('Give me the Ban Users right so I can mute.')}")
    await _groupdb.set_warns(chat_id, user_id, 0)
    return f"🔇 {_group.mention(user_id, name)} — {MAX_WARNS} {font('warnings, muted for 1 day')}."


@app.on_message(filters.command(["warn", "unwarn", "warns"]) & filters.group & ~app.bl_users)
async def _warnings(_, m: types.Message):
    command = m.command[0].lower().split("@")[0]
    if not await _group.sender_allowed(m, RESTRICT):
        return await utils.notice(m, font("You need the Restrict Members admin right for that."))
    user_id, name, words = await _group.target(m)
    if not user_id:
        return await utils.notice(m, font("Reply to the user, or give their @username or ID."))

    chat_id = m.chat.id
    if command == "warns":
        return await utils.notice(
            m, f"⚠️ {_group.mention(user_id, name)}: {await _groupdb.warns(chat_id, user_id)}/{MAX_WARNS}"
        )
    if command == "unwarn":
        count = max(await _groupdb.warns(chat_id, user_id) - 1, 0)
        await _groupdb.set_warns(chat_id, user_id, count)
        await _groupdb.log(chat_id, _group.actor(m), "unwarn", name or str(user_id))
        return await utils.notice(m, f"✅ {_group.mention(user_id, name)}: {count}/{MAX_WARNS}")

    if user_id == app.id or await _group.is_staff(chat_id, user_id):
        return await utils.notice(m, font("I will not do that to an admin."))
    text = await _warn(chat_id, user_id, name)
    if words:
        text += f"\n📝 {escape(' '.join(words)[:200])}"
    await _groupdb.log(chat_id, _group.actor(m), "warn", name or str(user_id))
    await m.reply_text(
        text,
        reply_markup=_group.keyboard([_group.button(font("Remove warn"), f"adm unwarn {user_id}")]),
    )


@app.on_message(filters.command("purge") & filters.group & ~app.bl_users)
async def _purge(_, m: types.Message):
    if not await _group.sender_allowed(m, DELETE):
        return await utils.notice(m, font("You need the Delete Messages admin right for that."))
    if not m.reply_to_message:
        return await utils.notice(m, font("Reply to the first message you want removed."))
    if not await _group.bot_can(m.chat.id, DELETE):
        return await utils.notice(m, font("Give me the Delete Messages admin right first."))

    start = max(m.reply_to_message.id, m.id - PURGE_LIMIT + 1)
    ids = list(range(start, m.id + 1))
    try:
        for i in range(0, len(ids), 100):
            await app.delete_messages(m.chat.id, ids[i : i + 100])
    except errors.RPCError as ex:
        logger.warning("Purge failed in %s: %s", m.chat.id, type(ex).__name__)
    await _groupdb.log(m.chat.id, _group.actor(m), "purge", f"{len(ids)} messages")
    sent = await app.send_message(
        m.chat.id, f"🧹 {font('Purge done.')}", message_thread_id=m.message_thread_id
    )
    utils.delete_later(sent)


async def _log_text(chat_id: int) -> str:
    rows = await _groupdb.recent_logs(chat_id)
    lines = [
        f"• {r['at']} — {escape(r['admin'])}: {r['action']} {escape(r['target'])}" for r in rows
    ]
    return f"📜 <u><b>{font('Admin Logs')}</b></u>\n\n" + ("\n".join(lines) or font("Nothing yet."))


@app.on_message(filters.command(["adminlogs", "adminlog"]) & filters.group & ~app.bl_users)
async def _logs(_, m: types.Message):
    if not await _group.sender_allowed(m):
        return await utils.notice(m, font("Only group admins can do that."))
    await m.reply_text(await _log_text(m.chat.id))


# PANEL
def _panel_home() -> tuple[str, types.InlineKeyboardMarkup]:
    b = _group.button
    text = (
        f"⚙️ <u><b>{font('Admin Panel')}</b></u>\n\n"
        "/ban /unban /mute /unmute\n/warn /unwarn /warns\n/purge /adminlogs"
    )
    return text, _group.keyboard(
        [b(font("Protection"), "prot show"), b(font("Admin Logs"), "panel logs")],
        [b(font("Analytics"), "gs stats 1"), b(font("Top Chatters"), "gs top 1")],
        [b(font("Close"), "panel close")],
    )


@app.on_message(filters.command("panel") & filters.group & ~app.bl_users)
async def _panel(_, m: types.Message):
    if not await _group.sender_allowed(m):
        return await utils.notice(m, font("Only group admins can do that."))
    text, markup = _panel_home()
    await m.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^panel (home|logs|close)$") & ~app.bl_users)
async def _panel_cb(_, query: types.CallbackQuery):
    chat_id = query.message.chat.id
    if not await _group.allowed(chat_id, query.from_user.id):
        return await query.answer(font("Only group admins can do that."), show_alert=True)
    await query.answer()
    page = query.data.split()[1]
    if page == "close":
        return await query.message.delete()
    if page == "home":
        text, markup = _panel_home()
    else:
        text = await _log_text(chat_id)
        markup = _group.keyboard([_group.button(font("Back"), "panel home")])
    await query.edit_message_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^adm (unban|unmute|unwarn) \d+$") & ~app.bl_users)
async def _undo(_, query: types.CallbackQuery):
    chat_id, admin = query.message.chat.id, query.from_user
    if not await _group.allowed(chat_id, admin.id, RESTRICT):
        return await query.answer(
            font("You need the Restrict Members admin right for that."), show_alert=True
        )
    _, action, user_id = query.data.split()
    user_id = int(user_id)
    try:
        if action == "unwarn":
            await _groupdb.set_warns(chat_id, user_id, await _groupdb.warns(chat_id, user_id) - 1)
        else:
            await _apply(chat_id, user_id, action)
    except errors.RPCError:
        return await query.answer(
            font("I could not do that. Give me the Ban Users admin right."), show_alert=True
        )
    await _groupdb.log(chat_id, admin.first_name, action, str(user_id))
    await query.answer(font("Done."))
    await query.edit_message_text(
        f"✅ {_group.mention(user_id)}: {action} — {admin.mention}",
        reply_markup=types.InlineKeyboardMarkup([]),
    )
