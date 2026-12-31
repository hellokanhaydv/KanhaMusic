# Every text message the bot sends or edits goes out as a Telegram rich message.
# If Telegram refuses one, the ordinary message is sent instead.


from pyrogram import errors

from anony import logger

# options a rich message understands; anything else set keeps the ordinary one
SEND = {
    "disable_notification", "message_thread_id", "reply_parameters",
    "reply_markup", "protect_content", "effect_id",
}
EDIT = {"reply_markup"}


def _fits(text, kwargs: dict, allowed: set) -> bool:
    # <pre> keeps its own line breaks, leave those messages alone
    if not isinstance(text, str) or not text.strip() or "<pre" in text:
        return False
    return all(
        value is None or key in allowed or key == "link_preview_options"
        for key, value in kwargs.items()
    )


async def _attempt(call):
    try:
        return True, await call
    except (errors.FloodWait, errors.MessageNotModified):
        raise
    except (errors.RPCError, ValueError) as ex:
        logger.warning("Rich message failed: %s", ex)
        return False, None


def _page(text: str):
    # imported late: the helpers need the client that is still being built here
    from anony.helpers import _rich

    return _rich.page(text)


def apply(client) -> None:
    send, edit = client.send_message, client.edit_message_text

    async def send_message(chat_id, text=None, **kwargs):
        if _fits(text, kwargs, SEND):
            done, sent = await _attempt(
                client.send_rich_message(
                    chat_id=chat_id,
                    rich_message=_page(text),
                    **{k: v for k, v in kwargs.items() if k in SEND},
                )
            )
            if done:
                return sent
        return await send(chat_id=chat_id, text=text, **kwargs)

    async def edit_message_text(chat_id, message_id, text=None, **kwargs):
        if _fits(text, kwargs, EDIT):
            done, message = await _attempt(
                edit(
                    chat_id=chat_id,
                    message_id=message_id,
                    rich_message=_page(text),
                    reply_markup=kwargs.get("reply_markup"),
                )
            )
            if done:
                return message
        return await edit(chat_id=chat_id, message_id=message_id, text=text, **kwargs)

    client.send_message = send_message
    client.edit_message_text = edit_message_text
