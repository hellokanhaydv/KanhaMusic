# Shared checks for the group tools.


from html import escape

from pyrogram import enums, errors, types

from anony import app


def mention(user_id: int, name: str | None = None) -> str:
    return f'<a href="tg://user?id={user_id}">{escape(name or str(user_id))}</a>'


async def member(chat_id: int, user_id: int):
    try:
        return await app.get_chat_member(chat_id, user_id)
    except errors.RPCError:
        return None


async def is_staff(chat_id: int, user_id: int) -> bool:
    if user_id in app.sudoers:
        return True
    found = await member(chat_id, user_id)
    return bool(found) and found.status in (
        enums.ChatMemberStatus.OWNER,
        enums.ChatMemberStatus.ADMINISTRATOR,
    )


async def allowed(chat_id: int, user_id: int, right: str | None = None) -> bool:
    """An admin, holding `right` if one is named. Owner and sudoers always."""
    if user_id in app.sudoers:
        return True
    found = await member(chat_id, user_id)
    if not found:
        return False
    if found.status == enums.ChatMemberStatus.OWNER:
        return True
    if found.status != enums.ChatMemberStatus.ADMINISTRATOR:
        return False
    return not right or bool(getattr(found.privileges, right, False))


async def sender_allowed(m: types.Message, right: str | None = None) -> bool:
    # an anonymous admin writes as the group itself
    if m.sender_chat and m.sender_chat.id == m.chat.id:
        return True
    return bool(m.from_user) and await allowed(m.chat.id, m.from_user.id, right)


async def bot_can(chat_id: int, right: str) -> bool:
    found = await member(chat_id, app.id)
    return bool(found and getattr(found.privileges, right, False))


def actor(m: types.Message) -> str:
    return m.from_user.first_name if m.from_user else "Anonymous admin"


async def target(m: types.Message) -> tuple[int | None, str | None, list[str]]:
    """Who a command is about: (id, name, the words after the target)."""
    args = m.command[1:]
    reply = m.reply_to_message
    # in a topic, a plain message can point at the service message that opened it
    if reply and reply.from_user and not reply.service:
        return reply.from_user.id, reply.from_user.first_name, args
    for entity in m.entities or []:
        if entity.type == enums.MessageEntityType.TEXT_MENTION:
            return entity.user.id, entity.user.first_name, args[1:]
    if not args:
        return None, None, args
    first, rest = args[0], args[1:]
    if not (first.isdigit() or first.startswith("@")):
        return None, None, args
    try:
        user = await app.get_users(int(first) if first.isdigit() else first)
        return user.id, user.first_name, rest
    except Exception:
        # an ID still works for someone the bot has never met, such as an unban
        return (int(first), None, rest) if first.isdigit() else (None, None, rest)


def button(text: str, data: str) -> types.InlineKeyboardButton:
    from anony.helpers import buttons

    return buttons.ikb(text=text, callback_data=data)


def keyboard(*rows) -> types.InlineKeyboardMarkup:
    return types.InlineKeyboardMarkup([list(row) for row in rows])
