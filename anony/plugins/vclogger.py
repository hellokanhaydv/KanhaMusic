# VC logger: says who joined and who left a group's voice chat.
# The assistant reads the list every few seconds, without joining the call.


import asyncio
from html import escape

from pyrogram import errors, filters, raw, types

from anony import app, config, db, lang, logger
from anony.core import emoji
from anony.helpers import buttons, can_manage_vc, utils

INTERVAL = 10  # seconds between two looks at a voice chat
LIMIT = 30  # names in one join or left message
DELETE_AFTER = 6  # seconds until the logger's messages disappear
MENU_AFTER = 60  # the settings message stays longer, to be tapped
LIST_AFTER = 8  # the list of who is in the voice chat

_FONT = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ᥲδᥴɗᥱfgɦijκᥣⲙᥒ᧐ρqrsᴛᥙ᥎ᥕ᥊yᤁ")

enabled: set[int] = set()
# chat id -> {user id: name} seen last time; missing until the first look
seen: dict[int, dict[int, str]] = {}


def font(text: str) -> str:
    return text.translate(_FONT)


def _support() -> types.InlineKeyboardMarkup:
    """The Support button under every logger message, in the plain white style."""
    icon = emoji.icon("👥")
    text = font("Support") if icon else f"👥 {font('Support')}"
    return types.InlineKeyboardMarkup(
        [[types.InlineKeyboardButton(
            text=text, icon_custom_emoji_id=icon, url=config.SUPPORT_CHAT
        )]]
    )


async def _call_of(client, chat_id: int):
    """The group's running voice chat, or None."""
    try:
        peer = await client.resolve_peer(chat_id)
    except (errors.RPCError, KeyError, ValueError):
        # a fresh session does not know the group until it has listed its chats
        async for _ in client.get_dialogs():
            pass
        peer = await client.resolve_peer(chat_id)
    full = await client.invoke(raw.functions.channels.GetFullChannel(channel=peer))
    return full.full_chat.call


async def participants(chat_id: int) -> dict[int, str] | None:
    """Everyone in the voice chat except the assistant; None without a call."""
    client = await db.get_client(chat_id)
    call = await _call_of(client, chat_id)
    if not call:
        return None

    people, offset = {}, ""
    while True:
        result = await client.invoke(
            raw.functions.phone.GetGroupParticipants(
                call=call, ids=[], sources=[], offset=offset, limit=200
            )
        )
        users = {user.id: user for user in result.users}
        chats = {chat.id: chat for chat in result.chats}
        for item in result.participants:
            if item.is_self or item.left:
                continue
            peer = item.peer
            if isinstance(peer, raw.types.PeerUser):
                user = users.get(peer.user_id)
                name = escape((user and user.first_name) or str(peer.user_id))
                people[peer.user_id] = (
                    f'<a href="tg://user?id={peer.user_id}">{name}</a>'
                )
            else:  # someone who joined as a channel or group
                key = getattr(peer, "channel_id", None) or peer.chat_id
                chat = chats.get(key)
                people[-key] = escape(chat.title if chat else str(key))
        offset = result.next_offset
        if not offset or not result.participants:
            return people


def _listing(title: str, icon: str, names: list[str]) -> str:
    lines = [f"{i}. {name}" for i, name in enumerate(names[:LIMIT], 1)]
    if len(names) > LIMIT:
        lines.append(f"+ {len(names) - LIMIT} {font('more')}")
    head = f"{emoji.premium(icon)} <u><b>{font(title)}</b></u>"
    return head + "\n\n" + "\n".join(lines)


async def check(chat_id: int) -> None:
    """Look at the voice chat once and report what changed."""
    now = await participants(chat_id) or {}
    before = seen.get(chat_id)
    seen[chat_id] = now
    if before is None:
        return

    for title, icon, names in (
        ("#ᴊᴏɪɴᴇᴅᴠᴄ", "✅", [name for key, name in now.items() if key not in before]),
        ("#ʟᴇꜰᴛᴠᴄ", "❌", [name for key, name in before.items() if key not in now]),
    ):
        if names:
            sent = await app.send_message(
                chat_id=chat_id,
                text=_listing(title, icon, names),
                disable_notification=True,
                reply_markup=_support(),
            )
            utils.delete_later(sent, delay=DELETE_AFTER)


async def watch() -> None:
    doc = await db.cache.find_one({"_id": "vclogger"}) or {}
    enabled.update(doc.get("chat_ids", []))
    while True:
        for chat_id in list(enabled):
            try:
                await check(chat_id)
            except errors.FloodWait as ex:
                await asyncio.sleep(ex.value)
            except Exception as ex:
                logger.warning("VC logger failed in %s: %s", chat_id, type(ex).__name__)
        await asyncio.sleep(INTERVAL)


async def _reply(m: types.Message, text: str, delay: int = DELETE_AFTER) -> None:
    """Answer a command, then delete both messages."""
    sent = await m.reply_text(text, reply_markup=_support())
    utils.delete_later(sent, m, delay=delay)


async def switch(chat_id: int, on: bool) -> str:
    """Turn the logger on or off and say how it went."""
    seen.pop(chat_id, None)
    if not on:
        enabled.discard(chat_id)
        await db.cache.update_one(
            {"_id": "vclogger"}, {"$pull": {"chat_ids": chat_id}}
        )
        return f"VC {font('logger is')} <b>off</b>."

    try:
        seen[chat_id] = await participants(chat_id) or {}
    except Exception as ex:
        logger.warning("VC logger failed in %s: %s", chat_id, type(ex).__name__)
        return (
            font("The assistant is not in this group yet. Play a song once with")
            + " /play, "
            + font("then try again.")
        )
    enabled.add(chat_id)
    await db.cache.update_one(
        {"_id": "vclogger"}, {"$addToSet": {"chat_ids": chat_id}}, upsert=True
    )
    return f"VC {font('logger is')} <b>on</b>."


def _menu(chat_id: int) -> tuple[str, types.InlineKeyboardMarkup]:
    """The settings message: whether it is on, with Enable and Disable."""
    state = "on ✅" if chat_id in enabled else "off ❌"
    text = f"{emoji.premium('🎙')} <u><b>VC {font('Logger')}</b></u>\n\n{font('Status')}: <b>{state}</b>"
    row = [
        buttons.ikb(text=font("Enable"), callback_data="vclog on"),
        buttons.ikb(text=font("Disable"), callback_data="vclog off"),
    ]
    return text, types.InlineKeyboardMarkup([row, *_support().inline_keyboard])


@app.on_message(
    filters.command(["vclogger"]) & filters.group & ~app.bl_users
)
@lang.language()
@can_manage_vc
async def _vclogger(_, m: types.Message):
    arg = m.command[1].lower() if len(m.command) > 1 else None
    if arg in ("on", "off"):
        return await _reply(m, await switch(m.chat.id, arg == "on"))

    text, markup = _menu(m.chat.id)
    sent = await m.reply_text(text, reply_markup=markup)
    utils.delete_later(sent, m, delay=MENU_AFTER)


@app.on_callback_query(filters.regex("^vclog ") & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _vclog_button(_, query: types.CallbackQuery):
    chat_id = query.message.chat.id
    on = query.data.split()[1] == "on"
    result = await switch(chat_id, on)
    if on and chat_id not in enabled:  # say why it could not be turned on
        await query.answer()
        sent = await query.message.reply_text(result, reply_markup=_support())
        return utils.delete_later(sent, delay=DELETE_AFTER)

    await query.answer(f"VC logger {'on' if on else 'off'}")
    text, markup = _menu(chat_id)
    try:
        await query.edit_message_text(text=text, reply_markup=markup)
    except errors.MessageNotModified:
        pass


@app.on_message(filters.command(["vclog", "vcusers", "vclist"]) & filters.group & ~app.bl_users)
@lang.language()
@can_manage_vc
async def _vcusers(_, m: types.Message):
    try:
        people = await participants(m.chat.id)
    except Exception as ex:
        logger.warning("VC list failed in %s: %s", m.chat.id, type(ex).__name__)
        return await _reply(
            m, font("Could not read the voice chat. Play a song once, then try again.")
        )
    if not people:
        return await _reply(m, font("Nobody is in the voice chat."))
    await _reply(
        m,
        _listing(f"In VC: {len(people)}", "🎙", list(people.values())),
        LIST_AFTER,
    )


watcher = asyncio.create_task(watch())
