# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import asyncio

from pyrogram import enums, errors, types

from anony.core import emoji
from anony import app, config, db, logger, queue, yt
from anony.helpers import utils


async def make_speaker(chat_id: int, user_id: int) -> bool:
    try:
        member = await app.get_chat_member(chat_id, user_id)
        if member.status == enums.ChatMemberStatus.OWNER or (
            member.privileges and member.privileges.can_manage_video_chats
        ):
            return True
        await app.promote_chat_member(
            chat_id,
            user_id,
            privileges=types.ChatPrivileges(can_manage_video_chats=True),
        )
        return True
    except Exception as ex:
        logger.warning("Assistant promote failed in %s: %s", chat_id, type(ex).__name__)
        return False


def checkUB(play):
    async def wrapper(_, m: types.Message):
        channel = m.chat.type == enums.ChatType.CHANNEL
        if not m.from_user and not channel:
            return await utils.notice(m, m.lang["play_user_invalid"])

        chat_id = m.chat.id
        if channel:
            emoji.channels.add(chat_id)
        if not channel and m.chat.type != enums.ChatType.SUPERGROUP:
            await utils.notice(m, m.lang["play_chat_invalid"])
            return await app.leave_chat(chat_id)

        saved = m.command[0].lower().endswith("playplaylist")
        if not saved and not m.reply_to_message and (
            len(m.command) < 2 or (len(m.command) == 2 and m.command[1] == "-f")
        ):
            return await utils.notice(m, m.lang["cplay_usage" if channel else "play_usage"])

        if len(queue.get_queue(chat_id)) >= config.QUEUE_LIMIT:
            return await utils.notice(m, m.lang["play_queue_full"].format(config.QUEUE_LIMIT))

        force = m.command[0].endswith("force") or (
            len(m.command) > 1 and "-f" in m.command[1]
        )
        video = m.command[0][0] == "v" and config.VIDEO_PLAY
        url = None if saved else utils.get_url(m)
        if url and yt.invalid(url):
            return await utils.notice(m, m.lang["play_not_found"].format(config.SUPPORT_CHAT))
        m3u8 = url and not yt.valid(url)

        play_mode = await db.get_play_mode(chat_id)
        if not channel and (play_mode or force):
            adminlist = await db.get_admins(chat_id)
            if (
                m.from_user.id not in adminlist
                and not await db.is_auth(chat_id, m.from_user.id)
                and not m.from_user.id in app.sudoers
            ):
                return await utils.notice(m, m.lang["play_admin"])

        if chat_id not in db.active_calls:
            client = await db.get_client(chat_id)
            try:
                member = await app.get_chat_member(chat_id, client.id)
                if member.status in [
                    enums.ChatMemberStatus.BANNED,
                    enums.ChatMemberStatus.RESTRICTED,
                ]:
                    try:
                        await app.unban_chat_member(
                            chat_id=chat_id, user_id=client.id
                        )
                    except Exception:
                        return await utils.notice(
                            m,
                            m.lang["play_banned"].format(
                                app.name,
                                client.id,
                                client.mention,
                                f"@{client.username}" if client.username else None,
                            )
                        )
            except errors.ChatAdminRequired:
                return await utils.notice(m, m.lang["admin_required"])
            except errors.UserNotParticipant:
                if m.chat.username:
                    invite_link = m.chat.username
                else:
                    try:
                        invite_link = (await app.get_chat(chat_id)).invite_link
                        if not invite_link:
                            invite_link = await app.export_chat_invite_link(chat_id)
                    except errors.ChatAdminRequired:
                        return await utils.notice(m, m.lang["admin_required"])
                    except Exception as ex:
                        return await utils.notice(
                            m,
                            m.lang["play_invite_error"].format(type(ex).__name__)
                        )

                umm = await m.reply_text(m.lang["play_invite"].format(app.name))
                await asyncio.sleep(2)
                try:
                    await client.join_chat(invite_link)
                except errors.UserAlreadyParticipant:
                    pass
                except errors.InviteRequestSent:
                    await asyncio.sleep(2)
                    try:
                        await app.approve_chat_join_request(chat_id, client.id)
                    except errors.HideRequesterMissing:
                        pass
                    except Exception as ex:
                        await umm.edit_text(
                            m.lang["play_invite_error"].format(type(ex).__name__)
                        )
                        return utils.delete_later(umm, m)
                except Exception as ex:
                    logger.error(f"Error joining chat - {chat_id}: {ex}")
                    await umm.edit_text(
                        m.lang["play_invite_error"].format(type(ex).__name__)
                    )
                    return utils.delete_later(umm, m)

                await umm.delete()

            # in a channel only admins can speak in the voice chat
            if channel and not await make_speaker(chat_id, client.id):
                return await utils.notice(
                    m,
                    m.lang["cplay_need_admin"].format(client.mention)
                )

        if await db.get_cmd_delete(chat_id):
            try:
                await m.delete()
            except Exception:
                pass

        return await play(_, m, force, m3u8, video, url)

    return wrapper
