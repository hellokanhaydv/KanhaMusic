# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
from html import escape

from ntgcalls import (ConnectionNotFound, TelegramServerError,
                      RTMPStreamingUnsupported, ConnectionError,
                      TransportParseException)
from pyrogram.errors import (ChatSendMediaForbidden, ChatSendPhotosForbidden,
                             MessageIdInvalid)
from pyrogram.types import InputMediaPhoto, LinkPreviewOptions, Message
from pytgcalls import PyTgCalls, exceptions, types
from pytgcalls.pytgcalls_session import PyTgCallsSession

from anony import (app, config, db, lang, logger,
                   queue, thumb, userbot, yt)
from anony.core import emoji
from anony.helpers import Media, Track, buttons, utils
from anony.helpers import _rich as rich


class TgCall(PyTgCalls):
    def __init__(self):
        self.clients = []
        self.history = {}
        self.tasks = set()

    async def delete_message(self, chat_id: int, media: Media | Track | None) -> None:
        """Delete the chat message belonging to a finished or skipped track."""
        if not media or not media.message_id:
            return
        try:
            await app.delete_messages(
                chat_id=chat_id, message_ids=media.message_id, revoke=True
            )
        except Exception:
            pass
        media.message_id = 0

    async def pause(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=True)
        try:
            return await client.pause(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def resume(self, chat_id: int) -> bool:
        client = await db.get_assistant(chat_id)
        await db.playing(chat_id, paused=False)
        try:
            return await client.resume(chat_id)
        except (ConnectionNotFound, exceptions.NotInCallError):
            await self.stop(chat_id)

    async def stop(self, chat_id: int, delete: bool = True) -> None:
        client = await db.get_assistant(chat_id)
        if delete:
            await self.delete_message(chat_id, queue.get_current(chat_id))
        queue.clear(chat_id)
        self.history.pop(chat_id, None)
        await db.remove_call(chat_id)
        await db.set_loop(chat_id, 0)

        try:
            await client.leave_call(chat_id, close=False)
        except Exception:
            pass


    def _later(self, coro) -> None:
        task = asyncio.create_task(coro)
        self.tasks.add(task)  # keeps the task alive until it finishes
        task.add_done_callback(self.tasks.discard)

    async def _drop_thumbnail(
        self, chat_id: int, media: Media | Track, text: str, delay: int = 10
    ) -> None:
        """After a few seconds keep only the song details and show the time bar.

        Telegram cannot take the photo off a message, so a text message
        replaces it.
        """
        old_id = media.message_id

        def playing() -> bool:
            return queue.get_current(chat_id) is media and media.message_id == old_id

        await asyncio.sleep(delay)
        if not old_id or not playing():
            return

        media.compact = True
        keyboard = buttons.controls(chat_id)
        try:
            if not config.THUMB_GEN:
                return await app.edit_message_reply_markup(
                    chat_id=chat_id, message_id=old_id, reply_markup=keyboard
                )
            try:
                sent = await app.send_rich_message(
                    chat_id=chat_id,
                    rich_message=rich.card(text),
                    reply_markup=keyboard,
                    disable_notification=True,
                )
            except Exception as ex:
                logger.warning("Rich message failed in %s: %s", chat_id, ex)
                sent = await app.send_message(
                    chat_id=chat_id,
                    text=text,
                    reply_markup=keyboard,
                    # or the song link would bring a picture back as a preview
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                    disable_notification=True,
                )
            if not playing():  # skipped or stopped while sending
                return await sent.delete()
            media.message_id = sent.id
            await app.delete_messages(
                chat_id=chat_id, message_ids=old_id, revoke=True
            )
        except Exception as ex:
            logger.warning("Thumbnail not removed in %s: %s", chat_id, type(ex).__name__)

    async def _start_stream(
        self, client, chat_id: int, media: Media | Track, seek_time: int
    ) -> None:
        stream = types.MediaStream(
            media_path=media.file_path,
            audio_parameters=types.AudioQuality.HIGH,
            video_parameters=types.VideoQuality.HD_720p,
            audio_flags=types.MediaStream.Flags.REQUIRED,
            video_flags=(
                types.MediaStream.Flags.AUTO_DETECT
                if media.video
                else types.MediaStream.Flags.IGNORE
            ),
            ffmpeg_parameters=f"-ss {seek_time}" if seek_time > 1 else None,
        )
        await client.play(
            chat_id=chat_id,
            stream=stream,
            config=types.GroupCallConfig(auto_start=False),
        )

    async def play_media(
        self,
        chat_id: int,
        message: Message,
        media: Media | Track,
        seek_time: int = 0,
    ) -> None:
        client = await db.get_assistant(chat_id)
        _lang = await lang.get_lang(chat_id)
        thumb_task = (
            asyncio.create_task(thumb.generate(media))
            if config.THUMB_GEN and isinstance(media, Track)
            else None
        )

        if not media.file_path:
            utils.delete_later(message)
            await message.edit_text(_lang["error_no_file"].format(config.SUPPORT_CHAT))
            media.message_id = 0
            return await self.play_next(chat_id)

        try:
            await self._start_stream(client, chat_id, media, seek_time)
            _thumb = (
                await thumb_task
                if thumb_task
                else config.DEFAULT_THUMB if config.THUMB_GEN else None
            )
            if not seek_time:
                media.time = 1
                media.compact = False
                await db.add_call(chat_id)
                text = _lang["play_media"].format(
                    media.url,
                    escape(media.title),
                    media.duration,
                    media.user,
                )
                # heading and details in one box, the credit in its own
                head, *details = [line for line in text.split("\n") if line]
                credit = "P᧐ᥕᥱrᥱɗ δy @KanhaYdv"
                # channels only get the plain text, without any emoji
                if chat_id in emoji.channels:
                    head = emoji.remove(head)
                else:
                    details = [
                        f"{emoji.premium(icon)} {line}"
                        for icon, line in zip(("🎵", "⏳", "👤"), details)
                    ]
                    credit = f"{emoji.premium('⚡')} {credit}"
                text = "\n\n".join((head, "\n".join(details)))
                text += f"\n<blockquote>{credit}</blockquote>"
                keyboard = buttons.controls(chat_id)
                try:
                    if _thumb:
                        await message.edit_media(
                            media=InputMediaPhoto(
                                media=_thumb,
                                caption=text,
                            ),
                            reply_markup=keyboard,
                        )
                    else:
                        await message.edit_text(text, reply_markup=keyboard)
                except (ChatSendMediaForbidden, ChatSendPhotosForbidden, MessageIdInvalid):
                    if _thumb:
                        sent = await app.send_photo(
                            chat_id=chat_id,
                            photo=_thumb,
                            caption=text,
                            reply_markup=keyboard,
                        )
                    else:
                        sent = await app.send_message(
                            chat_id=chat_id,
                            text=text,
                            reply_markup=keyboard,
                        )
                    media.message_id = sent.id
                self._later(self._drop_thumbnail(chat_id, media, text))
        except FileNotFoundError:
            utils.delete_later(message)
            await message.edit_text(_lang["error_no_file"].format(config.SUPPORT_CHAT))
            await self.play_next(chat_id)
        except exceptions.NoActiveGroupCall:
            await self.stop(chat_id, delete=False)
            utils.delete_later(message)
            await message.edit_text(_lang["error_no_call"])
        except exceptions.NoAudioSourceFound:
            utils.delete_later(message)
            await message.edit_text(_lang["error_no_audio"])
            await self.play_next(chat_id)
        except (ConnectionError, ConnectionNotFound, TelegramServerError,
                TransportParseException, TimeoutError):
            await self.stop(chat_id, delete=False)
            utils.delete_later(message)
            await message.edit_text(_lang["error_tg_server"])
        except RTMPStreamingUnsupported:
            await self.stop(chat_id, delete=False)
            utils.delete_later(message)
            await message.edit_text(_lang["error_rtmp"])


    async def replay(self, chat_id: int) -> None:
        if not await db.get_call(chat_id):
            return

        media = queue.get_current(chat_id)
        await self.delete_message(chat_id, media)
        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_again"])
        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def play_next(self, chat_id: int) -> None:
        if loop := await db.get_loop(chat_id):
            await db.set_loop(chat_id, loop - 1)
            return await self.replay(chat_id)

        last = queue.get_current(chat_id)
        if isinstance(last, Track):
            history = self.history.setdefault(chat_id, [])
            history.append(last.id)
            del history[:-50]

        # remove the finished song's message
        await self.delete_message(chat_id, last)
        if last:
            last.message_id = 0
        media = queue.get_next(chat_id)
        try:
            if media.message_id:
                await app.delete_messages(
                    chat_id=chat_id,
                    message_ids=media.message_id,
                    revoke=True,
                )
                media.message_id = 0
        except Exception:
            pass

        if not media and chat_id in db.autoplay and isinstance(last, Track):
            skip = set(self.history[chat_id])
            for _ in range(3):  # try another song if a download fails
                track = await yt.related(last, skip, config.DURATION_LIMIT)
                if not track:
                    break
                skip.add(track.id)
                track.video = last.video
                track.user = app.mention
                track.file_path = await yt.download(track.id, video=track.video)
                # /stop may have run, or a user added a song, meanwhile
                if not await db.get_call(chat_id):
                    return
                if media := queue.get_current(chat_id):
                    break
                if track.file_path:
                    media = track
                    queue.add(chat_id, media)
                    break
                logger.warning("Autoplay download failed: %s", track.id)

        if not media:
            return await self.stop(chat_id)

        _lang = await lang.get_lang(chat_id)
        msg = await app.send_message(chat_id=chat_id, text=_lang["play_next"])
        if not media.file_path:
            media.file_path = await yt.download(media.id, video=media.video)
            if not media.file_path:
                await self.play_next(chat_id)
                utils.delete_later(msg)
                return await msg.edit_text(
                    _lang["error_no_file"].format(config.SUPPORT_CHAT)
                )

        media.message_id = msg.id
        await self.play_media(chat_id, msg, media)


    async def ping(self) -> float:
        pings = [client.ping for client in self.clients]
        return round(sum(pings) / len(pings), 2)


    async def decorators(self, client: PyTgCalls) -> None:
        @client.on_update()
        async def update_handler(_, update: types.Update) -> None:
            if isinstance(update, types.StreamEnded):
                if update.stream_type == types.StreamEnded.Type.AUDIO:
                    await self.play_next(update.chat_id)
            elif isinstance(update, types.ChatUpdate):
                if update.status in [
                    types.ChatUpdate.Status.KICKED,
                    types.ChatUpdate.Status.LEFT_GROUP,
                    types.ChatUpdate.Status.CLOSED_VOICE_CHAT,
                ]:
                    await self.stop(update.chat_id)


    async def boot(self) -> None:
        PyTgCallsSession.notice_displayed = True
        for ub in userbot.clients:
            client = PyTgCalls(ub)
            await client.start()
            self.clients.append(client)
            await self.decorators(client)
        logger.info("PyTgCalls client(s) started.")
