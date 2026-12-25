# START_IMG and PING_IMG can be a photo link or a video (.mp4) link.


from pyrogram import types


def _is_video(url: str) -> bool:
    return url.split("?")[0].lower().endswith((".mp4", ".gif"))


async def reply_media(message: types.Message, url: str, **kwargs) -> types.Message:
    if _is_video(url):
        return await message.reply_animation(animation=url, **kwargs)
    return await message.reply_photo(photo=url, **kwargs)


async def send_media(client, chat_id: int, url: str, **kwargs) -> types.Message:
    if _is_video(url):
        return await client.send_animation(chat_id=chat_id, animation=url, **kwargs)
    return await client.send_photo(chat_id=chat_id, photo=url, **kwargs)


def input_media(url: str, caption: str) -> types.InputMedia:
    cls = types.InputMediaAnimation if _is_video(url) else types.InputMediaPhoto
    return cls(media=url, caption=caption)
