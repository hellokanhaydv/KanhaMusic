# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang
from anony.helpers import buttons, can_manage_vc, mention_of, utils


@app.on_message(
    (
        filters.command(["pause"]) & filters.group
        | filters.command(["cpause"]) & filters.channel
    )
    & ~app.bl_users
)
@lang.language(channel=True)
@can_manage_vc
async def _pause(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await utils.notice(m, m.lang["not_playing"])

    if not await db.playing(m.chat.id):
        return await utils.notice(m, m.lang["play_already_paused"])

    await anon.pause(m.chat.id)
    await utils.notice(
        m,
        m.lang["play_paused"].format(mention_of(m)),
        reply_markup=buttons.controls(m.chat.id),
    )
