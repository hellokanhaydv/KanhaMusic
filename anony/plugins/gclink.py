# Invite links of the groups the bot is in, for the owner only.

import asyncio
from html import escape

from pyrogram import enums, errors, filters, types

from anony import app, db, logger
from anony.helpers._font import font


async def group_line(chat_id: int) -> str | None:
    """Title and link of a group, or None if the bot cannot see it any more."""
    try:
        chat = await app.get_chat(chat_id)
    except errors.FloodWait as ex:
        await asyncio.sleep(ex.value)
        return await group_line(chat_id)
    except Exception:
        return None

    if chat.username:
        link = f"https://t.me/{chat.username}"
    else:
        link = chat.invite_link
        if not link:
            # needs the bot to be an admin who may invite users
            try:
                link = await app.export_chat_invite_link(chat_id)
            except Exception:
                link = font("link nahi mila (bot ko invite users wala admin banayein)")
    return f"{escape(chat.title or str(chat_id))}\n<code>{chat_id}</code>\n{link}"


async def send_group_link(chat_id: int) -> None:
    """Tell the owner about a group the bot was added to."""
    try:
        if line := await group_line(chat_id):
            await app.send_message(app.owner, f"{font('Bot is group mein add hai')}:\n\n{line}")
    except Exception as ex:
        logger.warning(f"Group link not sent to owner: {type(ex).__name__}")


@app.on_chat_member_updated(group=21)
async def _made_admin(_, update: types.ChatMemberUpdated):
    # a private group has no link until the bot becomes an admin
    new, old = update.new_chat_member, update.old_chat_member
    admin = enums.ChatMemberStatus.ADMINISTRATOR
    if not new or not new.user or new.user.id != app.id or update.chat.username:
        return
    if update.chat.type != enums.ChatType.SUPERGROUP:
        return
    if new.status == admin and (not old or old.status != admin):
        await send_group_link(update.chat.id)


@app.on_message(filters.command(["gclink"]) & filters.user(app.owner))
async def _gclink(_, m: types.Message):
    # always answer in private: the links must not show up in a group
    owner = m.from_user.id
    await app.send_message(owner, font("Group links nikal raha hoon..."))

    text, total = "", 0
    for chat_id in list(await db.get_chats()):
        line = await group_line(chat_id)
        if not line:
            continue
        total += 1
        if len(text) + len(line) > 3500:
            await app.send_message(owner, text)
            text = ""
        text += f"{line}\n\n"

    if text:
        await app.send_message(owner, text)
    await app.send_message(owner, f"{font('Total groups')}: {total}")
