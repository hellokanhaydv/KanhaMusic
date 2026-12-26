# Users must join the support group and channel before using /start.
# Telegram only lets the bot check membership where it is an admin.

import re

from pyrogram import enums, errors, types

from anony import app, config, logger

TEXT = (
    "˹𐌺ᴧɴʜᴧ 𐌼υsɪᴄ˼ ♪\n\n"
    "B᧐ᴛ ᥙsᥱ κᥲrᥒᥱ sᥱ ρᥱɦᥣᥱ ɦᥲⲙᥲrᥲ Ᏽr᧐ᥙρ 𑀝ɦᥲᥒᥒᥱᥣ j᧐iᥒ κᥲrᥱ..!!\n\n"
    "J᧐iᥒ κᥲrᥒᥱ κᥱ δᥲᥲɗ Vᥱrify Pᥱr 𑀝ᥣiᥴκ 𐌺ᥲrᥱ..!!"
)
NOT_JOINED = "Pehle group aur channel dono join karein, phir Verify dabayein."


async def _joined(link: str, user_id: int) -> bool:
    # private invite links cannot be looked up, so they are not enforced
    match = re.search(r"(?:t\.me/|^@)([A-Za-z]\w{3,})/?$", link.strip())
    if not match:
        logger.warning("Force join skipped: support link is not a public username.")
        return True
    try:
        member = await app.get_chat_member(match[1], user_id)
    except errors.UserNotParticipant:
        return False
    except Exception as ex:
        # never lock everyone out because the bot cannot check
        logger.warning(f"Force join check failed for @{match[1]}: {type(ex).__name__}")
        return True
    if member.status == enums.ChatMemberStatus.RESTRICTED:
        return bool(member.is_member)
    return member.status not in (
        enums.ChatMemberStatus.LEFT,
        enums.ChatMemberStatus.BANNED,
    )


async def has_joined(user_id: int) -> bool:
    if user_id in app.sudoers:
        return True
    return await _joined(config.SUPPORT_CHAT, user_id) and await _joined(
        config.SUPPORT_CHANNEL, user_id
    )


def markup(_lang: dict) -> types.InlineKeyboardMarkup:
    button = types.InlineKeyboardButton
    return types.InlineKeyboardMarkup(
        [
            [
                button(text=_lang["support"], url=config.SUPPORT_CHAT),
                button(text=_lang["update"], url=config.SUPPORT_CHANNEL),
            ],
            [button(text="✅ Vᥱrify", callback_data="forcejoin")],
        ]
    )
