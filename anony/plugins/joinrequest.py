# Join request -> private welcome
# Original code © kirti Bots (kirtibots), MIT License


from html import escape

from pyrogram import enums, types

from anony import app, config, db, lang, logger
from anony.core.emoji import decorate
from anony.helpers import buttons
from anony.helpers._media import send_media


@app.on_chat_join_request(~app.bl_users)
async def join_request_welcome(_, request: types.ChatJoinRequest):
    user = request.from_user
    if not user or request.chat.id in db.blacklisted:
        return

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
            f"˹ᥙsᥱ /start ᴛ᧐ δᥱgiᥒ˼"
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
