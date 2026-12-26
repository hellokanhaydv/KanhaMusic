# Users must join the support group and channel before using /start.
# Telegram only lets the bot check membership where it is an admin.

import re

from pyrogram import enums, errors, types

from anony import app, config, logger
from anony.core import emoji

VIDEO = "https://files.catbox.moe/ocpwcz.mp4"

TEXT = (
    "˹𐌺ᴧɴʜᴧ 𐌼υsɪᴄ˼ ♪\n\n"
    "B᧐ᴛ ᥙsᥱ κᥲrᥒᥱ sᥱ ρᥱɦᥣᥱ ɦᥲⲙᥲrᥲ Ᏽr᧐ᥙρ 𑀝ɦᥲᥒᥒᥱᥣ j᧐iᥒ κᥲrᥱ..!!\n\n"
    "J᧐iᥒ κᥲrᥒᥱ κᥱ δᥲᥲɗ Vᥱrify Pᥱr 𑀝ᥣiᥴκ 𐌺ᥲrᥱ..!!"
)
NOT_JOINED = "Pehle group aur channel dono join karein, phir Verify dabayein."


def _username(link: str) -> str | None:
    # private invite links cannot be looked up
    match = re.search(r"(?:t\.me/|^@)([A-Za-z]\w{3,})/?$", link.strip())
    return match[1] if match else None


async def _joined(chat: int | str, user_id: int) -> bool:
    try:
        member = await app.get_chat_member(chat, user_id)
    except errors.UserNotParticipant:
        return False
    except Exception as ex:
        # never lock everyone out because the bot cannot check
        logger.warning(f"Force join check failed for {chat}: {type(ex).__name__}")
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
    links = (config.SUPPORT_CHAT, config.SUPPORT_CHANNEL)
    chats = [_username(link) for link in links] + [config.FORCE_JOIN_CHAT]
    for chat in chats:
        if chat and not await _joined(chat, user_id):
            return False
    return True


def markup(_lang: dict, icons: bool = True) -> types.InlineKeyboardMarkup:
    def button(text: str, icon: str, **kwargs) -> types.InlineKeyboardButton:
        icon_id = emoji.icon(icon) if icons else None
        if not icon_id:
            text = f"{icon} {text}"
        return types.InlineKeyboardButton(
            text=text, icon_custom_emoji_id=icon_id, **kwargs
        )

    return types.InlineKeyboardMarkup(
        [
            [
                button(_lang["support"], "👥", url=config.SUPPORT_CHAT),
                button(_lang["update"], "📢", url=config.SUPPORT_CHANNEL),
            ],
            [button("Vᥱrify", "✅", callback_data="forcejoin")],
        ]
    )


async def prompt(message: types.Message) -> None:
    """Send the join video, hidden behind a spoiler, with the text under it."""

    async def send(icons: bool):
        await message.reply_video(
            video=VIDEO,
            has_spoiler=True,
            caption=TEXT,
            reply_markup=markup(message.lang, icons),
        )

    try:
        await send(True)
    except errors.RPCError as ex:
        # premium button icons need the bot owner to have Telegram Premium
        logger.warning(f"Force join message retried without icons: {type(ex).__name__}")
        await send(False)
