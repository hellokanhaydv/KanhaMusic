# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang
from anony.helpers import can_manage_vc, mention_of, utils


@app.on_message(
    (
        filters.command(["end", "stop"]) & filters.group
        | filters.command(["cend", "cstop"]) & filters.channel
    )
    & ~app.bl_users
)
@lang.language(channel=True)
@can_manage_vc
async def _stop(_, m: types.Message):
    if len(m.command) > 1:
        return

    call = await db.get_call(m.chat.id)
    await anon.stop(m.chat.id)
    if not call:
        return await utils.notice(m, m.lang["not_playing"])

    await utils.notice(m, m.lang["play_stopped"].format(mention_of(m)))
