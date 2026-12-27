# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic

import asyncio
from html import escape
from pyrogram import enums, filters, types

from anony import app, config, db, lang
from anony.helpers import _forcejoin, buttons, utils
from anony.helpers._media import input_media, reply_media
from anony.plugins.autobroadcast import send_promo
from anony.plugins.gclink import send_group_link


@app.on_message(filters.command(["help"]) & filters.private & ~app.bl_users)
@lang.language()
async def _help(_, m: types.Message):
    await reply_media(
        m,
        config.START_IMG,
        caption=m.lang["help_menu"],
        reply_markup=buttons.help_markup(m.lang),
        quote=True,
    )


def _start_pm(_lang: dict, user: types.User) -> str:
    return _lang["start_pm"].format(
        user.mention, f"<a href=https://t.me/{app.username}>{escape(app.name)}</a>"
    )


@app.on_callback_query(filters.regex("^(forcejoin|joinverify)$") & ~app.bl_users)
@lang.language()
async def _verify(_, query: types.CallbackQuery):
    # Edit the message in place: after a join request the bot may no longer
    # be allowed to send new ones to someone who never started it.
    if not await _forcejoin.has_joined(query.from_user.id):
        await query.answer(_forcejoin.NOT_JOINED, show_alert=True)
        if query.data == "joinverify":
            await query.edit_message_media(
                media=types.InputMediaVideo(
                    media=_forcejoin.VIDEO,
                    caption=_forcejoin.TEXT,
                    has_spoiler=True,
                ),
                reply_markup=_forcejoin.markup(query.lang),
            )
        return

    await query.answer()
    await query.edit_message_media(
        media=input_media(config.START_IMG, _start_pm(query.lang, query.from_user)),
        reply_markup=buttons.start_key(query.lang, True),
    )


@app.on_message(filters.command(["start"]))
@lang.language()
async def start(_, message: types.Message):
    if message.from_user.id in app.bl_users and message.from_user.id not in db.notified:
        return await message.reply_text(message.lang["bl_user_notify"])

    private = message.chat.type == enums.ChatType.PRIVATE
    if private and not await _forcejoin.has_joined(message.from_user.id):
        await _forcejoin.prompt(message)
    elif len(message.command) > 1 and message.command[1] == "help":
        return await _help(_, message)
    else:
        _text = (
            _start_pm(message.lang, message.from_user)
            if private
            else message.lang["start_gp"].format(app.name)
        )
        await reply_media(
            message,
            config.START_IMG,
            caption=_text,
            reply_markup=buttons.start_key(message.lang, private),
            quote=not private,
        )

    if private:
        if await db.is_user(message.from_user.id):
            return
        await utils.send_log(message)
        await db.add_user(message.from_user.id)
    else:
        if await db.is_chat(message.chat.id):
            return
        await utils.send_log(message, True)
        await db.add_chat(message.chat.id)


@app.on_message(filters.command(["playmode", "settings"]) & filters.group & ~app.bl_users)
@lang.language()
async def settings(_, message: types.Message):
    admin_only = await db.get_play_mode(message.chat.id)
    cmd_delete = await db.get_cmd_delete(message.chat.id)
    _language = await db.get_lang(message.chat.id)
    await message.reply_text(
        text=message.lang["start_settings"].format(message.chat.title),
        reply_markup=buttons.settings_markup(
            message.lang, admin_only, cmd_delete, _language, message.chat.id
        ),
        quote=True,
    )


@app.on_message(filters.new_chat_members, group=7)
@lang.language()
async def _new_member(_, message: types.Message):
    if message.chat.type != enums.ChatType.SUPERGROUP:
        return await message.chat.leave()

    await asyncio.sleep(3)
    for member in message.new_chat_members:
        if member.id == app.id:
            await send_group_link(message.chat.id)
            if config.AUTO_BROADCAST:
                try:
                    await send_promo(message.chat.id)
                except Exception:
                    pass
            if await db.is_chat(message.chat.id):
                return
            await utils.send_log(message, True)
            await db.add_chat(message.chat.id)
