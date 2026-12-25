# Join request -> private welcome
# Original code © kirti Bots (kirtibots), MIT License


from html import escape

from pyrogram import enums, types

from anony import app, config, db, lang, logger
from anony.helpers import buttons


@app.on_chat_join_request(~app.bl_users)
async def join_request_welcome(_, request: types.ChatJoinRequest):
    user = request.from_user
    if not user or request.chat.id in db.blacklisted:
        return

    try:
        _lang = await lang.get_lang(request.chat.id)
        group_title = escape(request.chat.title or "ᴛʜɪs ɢʀᴏᴜᴘ")
        caption = (
            f"<b>❏ ˹ᴡєʟᴄᴏϻє, {user.mention} 🇮🇳˼</b>\n\n"
            f"˹ʏᴏᴜʀ ʀєǫᴜєsᴛ ᴛᴏ ᴊᴏɪη "
            f"<b>{group_title}</b> ʜᴧs ʙєєη ʀєᴄєɪᴠєᴅ˼ ✅\n\n"
            f"˹єηᴊσʏ ᴜηʟɪϻɪᴛєᴅ ϻᴜsɪᴄ ᴧηᴅ ᴠɪʙєs˼ 🎧\n\n"
            f"❏ ʜɪɢʜ ǫᴜᴧʟɪᴛʏ ϻᴜsɪᴄ 🎶\n"
            f"❏ ғᴧsᴛ & sϻᴏᴏᴛʜ ᴘʟᴧʏʙᴧᴄᴋ ♡\n"
            f"❏ sᴛᴧʙʟє ϻᴜsɪᴄ єxᴘєʀɪєηᴄє ✨\n\n"
            f"˹ᴜsє /start ᴛᴏ ʙєɢɪη˼"
        )
        keyboard = buttons.ikm(
            [
                [
                    buttons.ikb(
                        text=_lang["help"],
                        callback_data="help",
                        style=enums.ButtonStyle.PRIMARY,
                    )
                ],
                [
                    buttons.ikb(
                        text=_lang["update"],
                        url=config.SUPPORT_CHANNEL,
                        style=enums.ButtonStyle.SUCCESS,
                    ),
                    buttons.ikb(
                        text=_lang["support"],
                        url=config.SUPPORT_CHAT,
                        style=enums.ButtonStyle.SUCCESS,
                    ),
                ],
            ]
        )
        await app.send_photo(
            chat_id=user.id,
            photo=config.START_IMG,
            has_spoiler=True,
            caption=caption,
            reply_markup=keyboard,
        )
    except Exception as ex:
        logger.warning(f"Join request welcome failed for {user.id}: {type(ex).__name__}")
