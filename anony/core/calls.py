# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio
from json import JSONDecodeError

from ntgcalls import (ConnectionNotFound, TelegramServerError,
                      RTMPStreamingUnsupported, ConnectionError,
                      TransportParseException, FFmpegError)
from pyrogram.errors import (ChatSendMediaForbidden, ChatSendPhotosForbidden,
                             MessageIdInvalid)
from pyrogram.types import InputMediaPhoto, Message
from pytgcalls import PyTgCalls, exceptions, types
from pytgcalls.pytgcalls_session import PyTgCallsSession

from anony import (app, config, db, lang, logger,
                   queue, thumb, userbot, yt)
from anony.helpers import Media, Track, buttons


class TgCall(PyTgCalls):
    def __init__(self):
        self.clients = []
        self.history = {}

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


    async def _start_stream(
        self, client, chat_id: int, media: Media | Track, seek_time: int
    ) -> None:
        def build() -> types.MediaStream:
            params = []
            if media.file_path.startswith(yt.stream_prefix):
                # give up on a silent link after 10s (microseconds)
                params.append("-rw_timeout 10000000")
            if seek_time > 1:
                params.append(f"-ss {seek_time}")
            return types.MediaStream(
                media_path=media.file_path,
                audio_parameters=types.AudioQuality.HIGH,
                video_parameters=types.VideoQuality.HD_720p,
                audio_flags=types.MediaStream.Flags.REQUIRED,
                video_flags=(
                    types.MediaStream.Flags.AUTO_DETECT
                    if media.video
                    else types.MediaStream.Flags.IGNORE
                ),
                ffmpeg_parameters=" ".join(params) or None,
            )

        call_config = types.GroupCallConfig(auto_start=False)
        try:
            await client.play(chat_id=chat_id, stream=build(), config=call_config)
        except (
            exceptions.NoAudioSourceFound,
            FFmpegError,
            FileNotFoundError,
            JSONDecodeError,
            TimeoutError,
        ) as ex:
            # An instant-play link failed: download the song and try once more
            if not isinstance(media, Track) or not media.file_path.startswith(
                yt.stream_prefix
            ):
                raise
            logger.warning("Instant play failed: %s", type(ex).__name__)
            media.file_path = await yt.download(media.id, video=media.video)
            if not media.file_path:
                raise FileNotFoundError
            await client.play(chat_id=chat_id, stream=build(), config=call_config)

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
                await db.add_call(chat_id)
                text = _lang["play_media"].format(
                    media.url,
                    media.title,
                    media.duration,
                    media.user,
                )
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
        except FileNotFoundError:
            await message.edit_text(_lang["error_no_file"].format(config.SUPPORT_CHAT))
            await self.play_next(chat_id)
        except exceptions.NoActiveGroupCall:
            await self.stop(chat_id, delete=False)
            await message.edit_text(_lang["error_no_call"])
        except exceptions.NoAudioSourceFound:
            await message.edit_text(_lang["error_no_audio"])
            await self.play_next(chat_id)
        except (ConnectionError, ConnectionNotFound, TelegramServerError,
                TransportParseException, TimeoutError):
            await self.stop(chat_id, delete=False)
            await message.edit_text(_lang["error_tg_server"])
        except RTMPStreamingUnsupported:
            await self.stop(chat_id, delete=False)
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

        # keep the finished song's message, only remove its buttons
        if last and last.message_id:
            try:
                await app.edit_message_reply_markup(
                    chat_id=chat_id, message_id=last.message_id, reply_markup=None
                )
            except Exception:
                pass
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
            media.file_path = yt.stream_url(
                media.id, media.video
            ) or await yt.download(media.id, video=media.video)
            if not media.file_path:
                await self.play_next(chat_id)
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
