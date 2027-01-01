# Every text message the bot sends or edits goes out as a Telegram rich message,
# with its buttons inside the message. If Telegram refuses one, the ordinary
# message with the keyboard under it is sent instead.


from html import escape

from pyrogram import enums, errors, types

from anony import logger

# options a rich message understands; anything else set keeps the ordinary one
SEND = {
    "disable_notification", "message_thread_id", "reply_parameters",
    "reply_markup", "protect_content", "effect_id",
}
EDIT = {"reply_markup"}
STYLES = {
    enums.ButtonStyle.PRIMARY: "primary",
    enums.ButtonStyle.SUCCESS: "success",
    enums.ButtonStyle.DANGER: "danger",
}
# how many sent messages are remembered, to redraw their buttons later
REMEMBER = 5000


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

    from anony.core import emoji

    return _rich.page(emoji.decorate(text))


def _button(button) -> str | None:
    """The rich message tag for a keyboard button, None if there is none."""
    if button.callback_data is not None:
        kind, name, value = "callback_data", "data", button.callback_data
    elif button.url:
        kind, name, value = "url", "url", button.url
    elif button.copy_text:
        kind, name = "copy_text", "text"
        value = getattr(button.copy_text, "text", button.copy_text)
    else:
        return None
    label = escape(button.text)
    if button.icon_custom_emoji_id:
        from anony.core import emoji  # late, for the same reason as in _page

        icon = emoji.alt(button.icon_custom_emoji_id)
        if icon:
            label = (
                f'<tg-emoji emoji-id="{button.icon_custom_emoji_id}">{icon}</tg-emoji>'
                f" {label}"
            )
    style = STYLES.get(button.style)
    style = f' style="{style}"' if style else ""
    return f'<tg-button type="{kind}"{style} {name}="{escape(value)}">{label}</tg-button>'


def _rows(markup) -> str | None:
    """The keyboard as button rows, None if it has to stay under the message."""
    if not isinstance(markup, types.InlineKeyboardMarkup):
        return None
    html = ""
    for row in markup.inline_keyboard:
        tags = [_button(button) for button in row]
        if None in tags:
            return None
        html += f"<tg-button-row>{''.join(tags)}</tg-button-row>"
    return html or None


def apply(client) -> None:
    send, edit = client.send_message, client.edit_message_text
    send_rich = client.send_rich_message
    edit_markup = client.edit_message_reply_markup
    # (chat id, message id) -> the rich message's html without its buttons
    pages: dict[tuple, str] = {}

    def remember(chat_id, message_id, html: str) -> None:
        pages.pop((chat_id, message_id), None)
        pages[chat_id, message_id] = html
        if len(pages) > REMEMBER:
            del pages[next(iter(pages))]

    async def send_rich_message(chat_id, rich_message, **kwargs):
        html = rich_message.html
        rows = _rows(kwargs.get("reply_markup")) if html else None
        done = False
        if rows:
            done, sent = await _attempt(
                send_rich(
                    chat_id=chat_id,
                    rich_message=types.InputRichMessage(html=html + rows),
                    **{**kwargs, "reply_markup": None},
                )
            )
        if not done:
            sent = await send_rich(
                chat_id=chat_id, rich_message=rich_message, **kwargs
            )
        # with the keyboard underneath, a later change only has to touch that
        if html and sent and (done or not kwargs.get("reply_markup")):
            remember(sent.chat.id, sent.id, html)
        return sent

    async def edit_rich(chat_id, message_id, rich_message, reply_markup=None):
        html = rich_message.html
        rows = _rows(reply_markup) if html else None
        done = False
        if rows:
            done, message = await _attempt(
                edit(
                    chat_id=chat_id,
                    message_id=message_id,
                    rich_message=types.InputRichMessage(html=html + rows),
                )
            )
        if not done:
            message = await edit(
                chat_id=chat_id,
                message_id=message_id,
                rich_message=rich_message,
                reply_markup=reply_markup,
            )
        # an empty keyboard (buttons taken away) counts as none
        if html and (done or not getattr(reply_markup, "inline_keyboard", None)):
            remember(chat_id, message_id, html)
        else:
            pages.pop((chat_id, message_id), None)
        return message

    async def send_message(chat_id, text=None, **kwargs):
        if _fits(text, kwargs, SEND):
            done, sent = await _attempt(
                send_rich_message(
                    chat_id=chat_id,
                    rich_message=_page(text),
                    **{k: v for k, v in kwargs.items() if k in SEND},
                )
            )
            if done:
                return sent
        return await send(chat_id=chat_id, text=text, **kwargs)

    async def edit_message_text(chat_id, message_id, text=None, **kwargs):
        if kwargs.get("rich_message"):
            return await edit_rich(chat_id, message_id, **kwargs)
        if _fits(text, kwargs, EDIT):
            done, message = await _attempt(
                edit_rich(
                    chat_id, message_id, _page(text), kwargs.get("reply_markup")
                )
            )
            if done:
                return message
        pages.pop((chat_id, message_id), None)
        return await edit(chat_id=chat_id, message_id=message_id, text=text, **kwargs)

    async def edit_message_reply_markup(chat_id, message_id, reply_markup=None, **kwargs):
        html = pages.get((chat_id, message_id))
        if html and not any(kwargs.values()):
            done, message = await _attempt(
                edit_rich(
                    chat_id,
                    message_id,
                    types.InputRichMessage(html=html),
                    reply_markup,
                )
            )
            if done:
                return message
        return await edit_markup(
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=reply_markup,
            **kwargs,
        )

    def forgetting(method):
        """The message stops being a rich one, so drop what was remembered."""

        async def wrapper(chat_id, message_id, *args, **kwargs):
            pages.pop((chat_id, message_id), None)
            return await method(chat_id, message_id, *args, **kwargs)

        return wrapper

    client.send_message = send_message
    client.send_rich_message = send_rich_message
    client.edit_message_text = edit_message_text
    client.edit_message_reply_markup = edit_message_reply_markup
    for name in ("edit_message_caption", "edit_message_media"):
        if method := getattr(client, name, None):
            setattr(client, name, forgetting(method))
