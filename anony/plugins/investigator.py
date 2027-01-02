# Investigator: ID, username, premium and bio of a user, and the names and
# usernames the bot has seen them use. Telegram keeps no such history itself.


from html import escape

from pyrogram import enums, filters, raw, types

from anony import app, logger
from anony.helpers import _group, _groupdb, utils
from anony.helpers._font import font


async def _allowed(chat, asker_id: int, user_id: int) -> bool:
    """In a group only admins look others up; everyone may look at themselves."""
    return (
        chat.type == enums.ChatType.PRIVATE
        or asker_id == user_id
        or await _group.is_staff(chat.id, asker_id)
    )


async def _info_text(chat_id: int, user_id: int) -> str | None:
    try:
        user = await app.get_users(user_id)
    except Exception:
        return None
    name = " ".join(filter(None, (user.first_name, user.last_name)))
    await _groupdb.see_user(user.id, name, user.username or "")
    try:
        peer = await app.resolve_peer(user_id)
        bio = (await app.invoke(raw.functions.users.GetFullUser(id=peer))).full_user.about
    except Exception as ex:
        logger.warning("Bio read failed: %s", type(ex).__name__)
        bio = None
    lines = [
        f"🕵️ <u><b>{font('Investigator')}</b></u>\n",
        f"👤 {font('Name')}: {_group.mention(user.id, name)}",
        f"🆔 ID: <code>{user.id}</code>",
        f"🔗 {font('Username')}: {'@' + user.username if user.username else '—'}",
        f"⭐ Premium: {'✅' if user.is_premium else '❌'}",
        f"🤖 Bot: {'✅' if user.is_bot else '❌'}",
        f"📝 Bio: {escape(bio) if bio else '—'}",
    ]
    if chat_id < 0:
        lines.append(f"⚠️ {font('Warnings')}: {await _groupdb.warns(chat_id, user.id)}")
    return "\n".join(lines)


async def _history_text(user_id: int) -> str:
    rows = await _groupdb.history(user_id)
    lines = [
        f"• {r['at']} — {escape(r['name'] or '—')}"
        + (f" (@{r['username']})" if r["username"] else "")
        for r in reversed(rows)
    ]
    return (
        f"🗂 <u><b>{font('History')}</b></u> <code>{user_id}</code>\n\n"
        + ("\n".join(lines) or font("Nothing recorded yet."))
        + f"\n\n{font('Only what this bot has seen is recorded.')}"
    )


def _markup(user_id: int, page: str) -> types.InlineKeyboardMarkup:
    other, label = ("history", "History") if page == "info" else ("info", "Info")
    return _group.keyboard(
        [_group.button(font(label), f"inv {other} {user_id}")],
        [_group.button(font("Close"), f"inv close {user_id}")],
    )


@app.on_message(filters.command(["info", "whois", "history", "id"]) & ~app.bl_users)
async def _command(_, m: types.Message):
    command = m.command[0].lower().split("@")[0]
    if not m.from_user:
        return
    if len(m.command) > 1 or m.reply_to_message:
        user_id = (await _group.target(m))[0]
    else:
        user_id = m.from_user.id
    if not user_id:
        return await utils.notice(m, font("Reply to the user, or give their @username or ID."))

    if command == "id":
        text = f"🆔 {font('User')}: <code>{user_id}</code>"
        if m.chat.type != enums.ChatType.PRIVATE:
            text += f"\n💬 {font('Group')}: <code>{m.chat.id}</code>"
        return await m.reply_text(text)
    if not await _allowed(m.chat, m.from_user.id, user_id):
        return await utils.notice(m, font("Only group admins can look up others."))

    if command == "history":
        return await m.reply_text(await _history_text(user_id), reply_markup=_markup(user_id, "history"))
    text = await _info_text(m.chat.id, user_id)
    if not text:
        return await utils.notice(m, font("I have never seen that user."))
    await m.reply_text(text, reply_markup=_markup(user_id, "info"))


@app.on_callback_query(filters.regex(r"^inv (info|history|close) \d+$") & ~app.bl_users)
async def _callback(_, query: types.CallbackQuery):
    _, page, user_id = query.data.split()
    user_id, chat = int(user_id), query.message.chat
    if not await _allowed(chat, query.from_user.id, user_id):
        return await query.answer(font("Only group admins can do that."), show_alert=True)
    await query.answer()
    if page == "close":
        return await query.message.delete()
    text = await (_history_text(user_id) if page == "history" else _info_text(chat.id, user_id))
    if text:
        await query.edit_message_text(text, reply_markup=_markup(user_id, page))
