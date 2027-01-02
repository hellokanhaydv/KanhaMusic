# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from py_yt import VideosSearch
from pyrogram import types

from anony import app
from anony.core import emoji
from anony.helpers import buttons


@app.on_inline_query(~app.bl_users)
async def inline_query_handler(_, query: types.InlineQuery):
    text = query.query.strip().lower()
    if not text:
        return

    try:
        search = VideosSearch(text, limit=15)
        results = (await search.next()).get("result", [])

        answers = []
        for video in results:
            title = video.get("title", "Uᥒκᥒ᧐ᥕᥒ Tiᴛᥣᥱ").title()
            duration = video.get("duration", "N/A")
            views = video.get("viewCount", {}).get("short", "N/A")
            thumbnail = video.get("thumbnails", [{}])[0].get("url", "").split("?")[0]
            channel = video.get("channel", {}).get("name", "Uᥒκᥒ᧐ᥕᥒ Cɦᥲᥒᥒᥱᥣ")
            channellink = video.get("channel", {}).get("link", "https://youtube.com")
            link = video.get("link", "https://youtube.com")
            published = video.get("publishedTime", "N/A")

            description = f"{views} | {duration} | {channel} | {published}"
            caption = (
                f"<b>Tiᴛᥣᥱ:</b> <a href='{link}'>{title[:250]}</a>\n\n"
                f"<b>Dᥙrᥲᴛi᧐ᥒ:</b> {duration}\n"
                f"<b>Viᥱᥕs:</b> <code>{views}</code>\n"
                f"<b>Cɦᥲᥒᥒᥱᥣ:</b> <a href='{channellink}'>{channel}</a>\n"
                f"<b>Pᥙδᥣisɦᥱɗ:</b> {published}\n\n"
                f"<u>Fᥱᴛᥴɦᥱɗ δy {app.name}</u>"
            )

            answers.append(
                types.InlineQueryResultPhoto(
                    photo_url=thumbnail,
                    title=emoji.plain(title),
                    description=emoji.plain(description),
                    caption=caption,
                    reply_markup=buttons.yt_key(link),
                )
            )

        if answers:
            await app.answer_inline_query(query.id, results=answers, cache_time=5)
    except Exception:
        pass
