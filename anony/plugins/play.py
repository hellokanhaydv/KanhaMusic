# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from html import escape
from pathlib import Path

from pyrogram import filters, types

from anony.core import emoji
from anony import anon, app, config, db, lang, logger, queue, tg, yt
from anony.helpers import _rich as rich
from anony.helpers import buttons, mention_of, utils
from anony.helpers._play import checkUB


def playlist_to_queue(chat_id: int, tracks: list) -> str:
    text = "<blockquote expandable>"
    for track in tracks:
        pos = queue.add(chat_id, track)
        text += f"<b>{pos}.</b> {track.title}\n"
    text = text[:1948] + "</blockquote>"
    return text

@app.on_message(
    (
        filters.command(["play", "playforce", "vplay", "vplayforce"])
        & filters.group
        | filters.command(["cplay", "cplayforce"]) & filters.channel
    )
    & ~app.bl_users
)
@lang.language(channel=True)
@checkUB
async def play_hndlr(
    _,
    m: types.Message,
    force: bool = False,
    m3u8: bool = False,
    video: bool = False,
    url: str = None,
) -> None:
    sent = await m.reply_text(m.lang["play_searching"])
    file = None
    mention = mention_of(m)
    media = tg.get_media(m.reply_to_message) if m.reply_to_message else None
    tracks = []

    if media:
        setattr(sent, "lang", m.lang)
        file = await tg.download(m.reply_to_message, sent)

    elif m3u8:
        file = await tg.process_m3u8(url, sent.id, video)

    elif url:
        if "playlist" in url:
            await sent.edit_text(m.lang["playlist_fetch"])
            tracks = await yt.playlist(
                config.PLAYLIST_LIMIT, mention, url, video
            )

            if not tracks:
                utils.delete_later(sent, m)
                return await sent.edit_text(m.lang["playlist_error"])

            file = tracks[0]
            tracks.remove(file)
            file.message_id = sent.id
        else:
            file = await yt.search(url, sent.id, video=video)

        if not file:
            utils.delete_later(sent, m)
            return await sent.edit_text(
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    elif len(m.command) >= 2:
        query = " ".join(m.command[1:])
        file = await yt.search(query, sent.id, video=video)
        if not file:
            utils.delete_later(sent, m)
            return await sent.edit_text(
                m.lang["play_not_found"].format(config.SUPPORT_CHAT)
            )

    if not file:
        utils.delete_later(sent, m)
        return await sent.edit_text(m.lang["play_usage"])

    if file.duration_sec > config.DURATION_LIMIT:
        utils.delete_later(sent, m)
        return await sent.edit_text(
            m.lang["play_duration_limit"].format(config.DURATION_LIMIT // 60)
        )

    if await db.is_logger():
        await utils.play_log(m, sent.link, file.title, file.duration)

    file.user = mention
    if force:
        await anon.delete_message(m.chat.id, queue.get_current(m.chat.id))
        queue.force_add(m.chat.id, file)
    else:
        position = queue.add(m.chat.id, file)

        if position != 0 or await db.get_call(m.chat.id):
            text = m.lang["play_queued"].format(
                position,
                file.url,
                escape(file.title),
                file.duration,
                mention,
            )
            # channels only get the plain text, without any emoji
            if m.chat.id in emoji.channels:
                text = emoji.remove(text)
            else:
                text = emoji.details(text)
            keyboard = buttons.play_queued(m.chat.id, file.id, m.lang["play_now"])
            try:
                await app.edit_message_text(
                    chat_id=m.chat.id,
                    message_id=sent.id,
                    rich_message=rich.card(text),
                    reply_markup=keyboard,
                )
            except Exception as ex:
                logger.warning("Rich message failed in %s: %s", m.chat.id, ex)
                await sent.edit_text(text, reply_markup=keyboard)
            utils.delete_later(sent, m)
            if tracks:
                added = playlist_to_queue(m.chat.id, tracks)
                notice = await app.send_message(
                    chat_id=m.chat.id,
                    text=m.lang["playlist_queued"].format(len(tracks)) + added,
                )
                utils.delete_later(notice)
            return

    if not file.file_path:
        fname = f"downloads/{file.id}.{'mp4' if video else 'webm'}"
        if Path(fname).exists():
            file.file_path = fname
        else:
            await sent.edit_text(m.lang["play_downloading"])
            file.file_path = await yt.download(file.id, video=video)

    await anon.play_media(chat_id=m.chat.id, message=sent, media=file)
    utils.delete_later(m)
    if not tracks:
        return
    added = playlist_to_queue(m.chat.id, tracks)
    notice = await app.send_message(
        chat_id=m.chat.id,
        text=m.lang["playlist_queued"].format(len(tracks)) + added,
    )
    utils.delete_later(notice)
