# START_IMG and PING_IMG can be a photo link or a video (.mp4) link.


from pyrogram import enums, errors, types

from anony import logger
from anony.helpers import _rich


def _is_video(url: str) -> bool:
    return url.split("?")[0].lower().endswith((".mp4", ".gif"))


async def reply_media(message: types.Message, url: str, **kwargs) -> types.Message:
    """Reply with the media and caption laid out as one rich message."""
    quote = kwargs.pop("quote", None)
    if quote is None:
        quote = message.chat.type != enums.ChatType.PRIVATE
    try:
        return await message._client.send_rich_message(
            chat_id=message.chat.id,
            rich_message=_rich.page(kwargs["caption"], url),
            reply_markup=kwargs.get("reply_markup"),
            reply_parameters=(
                types.ReplyParameters(message_id=message.id) if quote else None
            ),
            message_thread_id=message.message_thread_id,
        )
    except errors.FloodWait:
        raise
    except errors.RPCError as ex:
        logger.warning("Rich message failed: %s", ex)
    # Message.reply_* always quotes, so an unquoted answer is a plain send
    if not quote:
        return await send_media(
            message._client,
            message.chat.id,
            url,
            message_thread_id=message.message_thread_id,
            **kwargs,
        )
    if _is_video(url):
        return await message.reply_animation(animation=url, **kwargs)
    return await message.reply_photo(photo=url, **kwargs)


async def send_media(client, chat_id: int, url: str, **kwargs) -> types.Message:
    try:
        return await client.send_rich_message(
            chat_id=chat_id,
            rich_message=_rich.page(kwargs["caption"], url),
            reply_markup=kwargs.get("reply_markup"),
        )
    except errors.FloodWait:
        raise
    except errors.RPCError as ex:
        logger.warning("Rich message failed: %s", ex)
    if _is_video(url):
        return await client.send_animation(chat_id=chat_id, animation=url, **kwargs)
    return await client.send_photo(chat_id=chat_id, photo=url, **kwargs)


async def edit_media(
    message: types.Message, url: str, caption: str, reply_markup=None
) -> None:
    """Turn a message into the media and caption, as a rich message."""
    try:
        await message._client.edit_message_text(
            chat_id=message.chat.id,
            message_id=message.id,
            rich_message=_rich.page(caption, url),
            reply_markup=reply_markup,
        )
    except (errors.FloodWait, errors.MessageNotModified):
        raise
    except errors.RPCError as ex:
        logger.warning("Rich message failed: %s", ex)
        cls = types.InputMediaAnimation if _is_video(url) else types.InputMediaPhoto
        await message.edit_media(
            media=cls(media=url, caption=caption), reply_markup=reply_markup
        )
