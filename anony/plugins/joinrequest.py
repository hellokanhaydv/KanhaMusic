# Join request -> private welcome
# Original code © kirti Bots (kirtibots), MIT License


from html import escape

from pyrogram import errors, filters, types

from anony import app, config, db, lang, logger
from anony.core.emoji import decorate
from anony.helpers import buttons, utils
from anony.helpers._font import font
from anony.helpers._media import send_media
from anony.plugins.bioprotect import is_group_admin, sent_by_admin


@app.on_chat_join_request(~app.bl_users)
async def join_request_welcome(_, request: types.ChatJoinRequest):
    user = request.from_user
    if not user or request.chat.id in db.blacklisted:
        return

    await ask_admins(request)
    try:
        _lang = await lang.get_lang(request.chat.id)
        group_title = escape(request.chat.title or "ᴛɦis gr᧐ᥙρ")
        caption = (
            f"<b>❏ ˹ᥕᥱᥣᥴ᧐ⲙᥱ, {user.mention} 🇮🇳˼</b>\n\n"
            f"˹y᧐ᥙr rᥱqᥙᥱsᴛ ᴛ᧐ j᧐iᥒ "
            f"<b>{group_title}</b> ɦᥲs δᥱᥱᥒ rᥱᥴᥱi᥎ᥱɗ˼ ✅\n\n"
            f"˹ᥱᥒj᧐y ᥙᥒᥣiⲙiᴛᥱɗ ⲙᥙsiᥴ ᥲᥒɗ ᥎iδᥱs˼ 🎧\n\n"
            f"❏ ɦigɦ qᥙᥲᥣiᴛy ⲙᥙsiᥴ 🎶\n"
            f"❏ fᥲsᴛ & sⲙ᧐᧐ᴛɦ ρᥣᥲyδᥲᥴκ ♡\n"
            f"❏ sᴛᥲδᥣᥱ ⲙᥙsiᥴ ᥱ᥊ρᥱriᥱᥒᥴᥱ ✨\n\n"
            f"˹ᴛᥲρ Vᥱrify ᴛ᧐ δᥱgiᥒ˼"
        )
        keyboard = buttons.ikm(
            [[buttons.icon_button("Vᥱrify", "✅", callback_data="joinverify")]]
        )
        await send_media(
            app,
            user.id,
            config.START_IMG,
            has_spoiler=True,
            caption=decorate(caption),
            reply_markup=keyboard,
        )
    except Exception as ex:
        logger.warning(f"Join request welcome failed for {user.id}: {type(ex).__name__}")


async def ask_admins(request: types.ChatJoinRequest) -> None:
    """Put the request in the group, for an admin to approve or unapprove."""
    chat_id, user = request.chat.id, request.from_user
    if not await db.get_join_card(chat_id):
        return
    row = [
        buttons.ikb(text=font("Approve"), callback_data=f"join ok {user.id}"),
        buttons.ikb(text=font("Unapprove"), callback_data=f"join no {user.id}"),
    ]
    try:
        await app.send_message(
            chat_id=chat_id,
            text=(
                f"🙋 <u><b>{font('New Join Request')}</b></u>\n\n"
                f"👤 {font('Name')}: {user.mention}\n"
                f"🆔 ID: <code>{user.id}</code>\n\n"
                f"{font('Only admins can answer this request.')}"
            ),
            reply_markup=types.InlineKeyboardMarkup([row]),
        )
    except errors.RPCError as ex:
        logger.warning(f"Join request card failed in {chat_id}: {type(ex).__name__}")


@app.on_message(filters.command("joinrequest") & filters.group & ~app.bl_users)
async def _toggle_command(_, m: types.Message):
    if not await sent_by_admin(m):
        return await utils.notice(m, font("Only group admins can do that."))

    choice = m.command[1].lower() if len(m.command) > 1 else None
    if choice not in ("on", "off"):
        state = "ON" if await db.get_join_card(m.chat.id) else "OFF"
        return await utils.notice(
            m, f"🙋 {font('Join request messages are')} {state}.\n<code>/joinrequest on|off</code>"
        )
    await db.set_join_card(m.chat.id, choice == "on")
    await utils.notice(m, f"🙋 {font('Join request messages are now')} {choice.upper()}.")


@app.on_message(filters.command("approveall") & filters.group & ~app.bl_users)
async def _approve_all(_, m: types.Message):
    if not await sent_by_admin(m):
        return await utils.notice(m, font("Only group admins can do that."))

    # Telegram lets only a user account approve everyone, so the assistant does it
    chat_id = m.chat.id
    client = await db.get_client(chat_id)
    try:
        try:
            await client.resolve_peer(chat_id)
        except (errors.RPCError, KeyError, ValueError):
            # a fresh session does not know the group until it has listed its chats
            async for _ in client.get_dialogs():
                pass
        await client.approve_all_chat_join_requests(chat_id)
    except errors.HideRequesterMissing:
        return await utils.notice(m, font("There are no pending join requests."))
    except (errors.RPCError, KeyError, ValueError) as ex:
        logger.warning(f"Approve all failed in {chat_id}: {type(ex).__name__}")
        return await utils.notice(
            m,
            f"{font('Add the assistant to this group as an admin with the Invite Users right, then try again.')}\n"
            f"👤 {client.mention} (<code>{client.id}</code>)",
        )
    await utils.notice(m, f"✅ {font('All pending join requests are approved.')}")


@app.on_callback_query(filters.regex(r"^join (ok|no) \d+$") & ~app.bl_users)
async def _answer_request(_, query: types.CallbackQuery):
    chat_id, admin = query.message.chat.id, query.from_user
    if admin.id not in app.sudoers and not await is_group_admin(chat_id, admin.id):
        return await query.answer(
            font("Only group admins can do that."), show_alert=True
        )

    _, choice, user_id = query.data.split()
    approve = choice == "ok"
    method = app.approve_chat_join_request if approve else app.decline_chat_join_request
    try:
        await method(chat_id, int(user_id))
    except (errors.UserAlreadyParticipant, errors.HideRequesterMissing):
        await query.answer(font("This request was already answered."), show_alert=True)
        return await query.message.delete()
    except (errors.RPCError, KeyError, ValueError) as ex:
        logger.warning(f"Join request answer failed in {chat_id}: {type(ex).__name__}")
        return await query.answer(
            font("I could not do that. Check that I may invite users."),
            show_alert=True,
        )

    await query.answer(font("Approved." if approve else "Unapproved."))
    mark, word = ("✅", "approved") if approve else ("❌", "unapproved")
    try:
        await query.edit_message_text(
            f"{mark} <a href=\"tg://user?id={user_id}\">{user_id}</a> "
            f"{font(word + ' by')} {admin.mention}.",
            reply_markup=types.InlineKeyboardMarkup([]),
        )
        utils.delete_later(query.message, delay=8)
    except errors.RPCError:
        pass
