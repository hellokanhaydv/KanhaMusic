# Group analytics: message counts for a day, a week and a month, and top chatters.
# The same pass over each message records name changes for the investigator.


from pyrogram import errors, filters, types

from anony import app, logger
from anony.helpers import _group, _groupdb
from anony.helpers._font import font

PERIODS = {1: "Daily", 7: "Weekly", 30: "Monthly"}
MEDALS = ("🥇", "🥈", "🥉")


# runs first, so that messages removed later are still counted
@app.on_message(filters.group & filters.incoming & ~filters.service, group=-3)
async def _count(_, m: types.Message):
    user = m.from_user
    if not user or user.is_bot or m.sender_chat:
        return
    name = " ".join(filter(None, (user.first_name, user.last_name)))
    try:
        await _groupdb.count_message(m.chat.id, user.id, name)
        await _groupdb.see_user(user.id, name, user.username or "")
    except Exception as ex:
        logger.warning("Message count failed: %s", type(ex).__name__)


async def _report(chat_id: int, kind: str, days: int) -> tuple[str, types.InlineKeyboardMarkup]:
    total, active, rows = await _groupdb.top_chatters(chat_id, days)
    if kind == "top":
        title = "Top Chatters"
        body = "\n".join(
            f"{MEDALS[i] if i < 3 else f'{i + 1}.'} {_group.mention(r['_id'], r['name'])} — {r['n']}"
            for i, r in enumerate(rows)
        ) or font("No messages counted yet.")
    else:
        title = "Group Analytics"
        body = (
            f"💬 {font('Messages')}: <b>{total}</b>\n"
            f"👥 {font('Active members')}: <b>{active}</b>\n"
            f"📈 {font('Per day')}: <b>{total // days}</b>"
        )
    text = f"📊 <u><b>{font(title)} — {font(PERIODS[days])}</b></u>\n\n{body}"
    other = "stats" if kind == "top" else "top"
    markup = _group.keyboard(
        [
            _group.button(("• " if d == days else "") + font(label), f"gs {kind} {d}")
            for d, label in PERIODS.items()
        ],
        [_group.button(font("Analytics" if other == "stats" else "Top Chatters"), f"gs {other} {days}")],
        [_group.button(font("Close"), "gs close 1")],
    )
    return text, markup


@app.on_message(filters.command(["gstats", "top", "topchatters"]) & filters.group & ~app.bl_users)
async def _command(_, m: types.Message):
    kind = "stats" if m.command[0].lower().startswith("gstats") else "top"
    word = m.command[1].lower() if len(m.command) > 1 else ""
    days = {"week": 7, "weekly": 7, "month": 30, "monthly": 30}.get(word, 1)
    text, markup = await _report(m.chat.id, kind, days)
    await m.reply_text(text, reply_markup=markup)


@app.on_callback_query(filters.regex(r"^gs (stats|top|close) (1|7|30)$") & ~app.bl_users)
async def _callback(_, query: types.CallbackQuery):
    _, kind, days = query.data.split()
    await query.answer()
    if kind == "close":
        return await query.message.delete()
    text, markup = await _report(query.message.chat.id, kind, int(days))
    try:
        await query.edit_message_text(text, reply_markup=markup)
    except errors.MessageNotModified:
        pass
