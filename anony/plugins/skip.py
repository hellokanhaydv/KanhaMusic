# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import filters, types

from anony import anon, app, db, lang
from anony.helpers import can_manage_vc, mention_of, utils


@app.on_message(
    (
        filters.command(["skip", "next"]) & filters.group
        | filters.command(["cskip"]) & filters.channel
    )
    & ~app.bl_users
)
@lang.language(channel=True)
@can_manage_vc
async def _skip(_, m: types.Message):
    if not await db.get_call(m.chat.id):
        return await utils.notice(m, m.lang["not_playing"])

    await anon.play_next(m.chat.id)
    await utils.notice(m, m.lang["play_skipped"].format(mention_of(m)))
