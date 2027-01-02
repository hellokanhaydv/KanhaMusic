# Bio link protection: a member with a link in their bio, or in the last post of
# the channel on their profile, has their message deleted. If the bot may also restrict members,
# they are muted unless an admin approves them in time.


import asyncio
import re
from html import escape
from time import monotonic

from pyrogram import enums, errors, filters, raw, types

from anony import app, db, logger, userbot
from anony.helpers import buttons, utils
from anony.helpers._font import font

APPROVE_WITHIN = 15  # seconds an admin has to press Approve
PROFILE_TTL = 60  # seconds a looked-up profile is reused
CACHE_SIZE = 10000


# a link, a username, or a bare domain; e-mail addresses are left alone
PROMO = re.compile(
    r"(?:https?://|tg://|www\.)\S+"
    r"|(?:t|telegram)\.(?:me|dog)/\S+"
    r"|(?<![\w@.])@[a-z]\w{3,31}"
    r"|(?<![\w@.-])(?:[a-z0-9-]+\.)+"
    r"(?:com|net|org|in|io|me|co|xyz|info|online|site|shop|store|link|top|live|"
    r"app|dev|biz|club|vip|pro|tv|cc|ly|gg|ru|uk|us)(?![\w.-]*@)(?!\w)",
    re.IGNORECASE,
)

# user id -> (when it was read, why the profile is not allowed or None)
profiles: dict[int, tuple[float, str | None]] = {}
lookups: dict[int, asyncio.Task] = {}
# (chat id, user id) -> the countdown of a warning that is still open
pending: dict[tuple[int, int], asyncio.Task | None] = {}
# (chat id, user id) -> when they were last found to be an admin
admins_seen: dict[tuple[int, int], float] = {}
complained: dict[int, float] = {}  # chat id -> last "give me permissions"


def _mention(user_id: int, name: str | None) -> str:
    return f'<a href="tg://user?id={user_id}">{escape(name or str(user_id))}</a>'


def _promo_in(message) -> bool:
    """A link or username in the text, behind a word, or on a button."""
    if PROMO.search(getattr(message, "message", None) or ""):
        return True
    links = (raw.types.MessageEntityTextUrl, raw.types.MessageEntityUrl,
             raw.types.MessageEntityMention)
    if any(isinstance(e, links) for e in getattr(message, "entities", None) or []):
        return True
    rows = getattr(getattr(message, "reply_markup", None), "rows", None) or []
    return any(getattr(button, "url", None) for row in rows for button in row.buttons)


async def _last_post_promotes(result) -> bool:
    """Whether the newest post of the profile's channel carries a link."""
    full = result.full_user
    last = full.personal_channel_message
    channel = next(
        (c for c in result.chats if c.id == full.personal_channel_id), None
    )
    if not last or not channel:
        return False
    # an album is several messages and any of them may hold the caption
    ids = [raw.types.InputMessageID(id=i) for i in range(max(1, last - 9), last + 1)]
    try:
        posts = (
            await app.invoke(
                raw.functions.channels.GetMessages(
                    channel=raw.types.InputChannel(
                        channel_id=channel.id, access_hash=channel.access_hash
                    ),
                    id=ids,
                )
            )
        ).messages
    except Exception as ex:
        logger.warning("Bio channel check failed: %s", type(ex).__name__)
        return False
    newest = next((p for p in posts if p.id == last), None)
    if not newest:
        return False
    album = getattr(newest, "grouped_id", None)
    return any(
        _promo_in(p)
        for p in posts
        if p is newest or (album and getattr(p, "grouped_id", None) == album)
    )


async def _read_profile(user_id: int) -> str | None:
    peer = await app.resolve_peer(user_id)
    result = await app.invoke(raw.functions.users.GetFullUser(id=peer))
    full = result.full_user
    if full.about and PROMO.search(full.about):
        reason = "a link or username in the bio"
    elif full.personal_channel_id and await _last_post_promotes(result):
        reason = "a link in the last post of the profile's channel"
    else:
        reason = None
    profiles[user_id] = (monotonic(), reason)
    if len(profiles) > CACHE_SIZE:
        del profiles[next(iter(profiles))]
    return reason


async def violation(user_id: int) -> str | None:
    """Why this profile is not allowed, None if it is fine or unreadable."""
    cached = profiles.get(user_id)
    if cached and monotonic() - cached[0] < PROFILE_TTL:
        return cached[1]
    task = lookups.get(user_id)
    if not task:  # several messages at once share one request
        task = lookups[user_id] = asyncio.create_task(_read_profile(user_id))
        task.add_done_callback(lambda _: lookups.pop(user_id, None))
    try:
        return await task
    except Exception as ex:
        logger.warning("Bio check failed for %s: %s", user_id, type(ex).__name__)
        return None


async def is_group_admin(chat_id: int, user_id: int) -> bool:
    """Asked from Telegram, so a new or removed admin counts right away."""
    try:
        member = await app.get_chat_member(chat_id, user_id)
    except errors.RPCError:
        return False
    return member.status in (
        enums.ChatMemberStatus.ADMINISTRATOR,
        enums.ChatMemberStatus.OWNER,
    )


async def _rights(chat_id: int):
    try:
        return (await app.get_chat_member(chat_id, app.id)).privileges
    except errors.RPCError:
        return None


async def has_rights(chat_id: int) -> bool:
    """Deleting messages is all the protection needs to run."""
    rights = await _rights(chat_id)
    return bool(rights and rights.can_delete_messages)


async def can_mute(chat_id: int) -> bool:
    rights = await _rights(chat_id)
    return bool(rights and rights.can_restrict_members)


async def _say(chat_id: int, text: str, delay: int = 10, **kwargs) -> None:
    try:
        sent = await app.send_message(chat_id=chat_id, text=text, **kwargs)
    except errors.RPCError as ex:
        logger.warning("Bio protection message failed in %s: %s", chat_id, type(ex).__name__)
        return
    utils.delete_later(sent, delay=delay)


async def _need_rights(chat_id: int) -> None:
    if monotonic() - complained.get(chat_id, -600) < 600:
        return
    complained[chat_id] = monotonic()
    await _say(
        chat_id,
        font("Bio Link Protection needs the Delete Messages admin right, and Restrict Members to mute or unmute."),
    )


async def lift(chat_id: int, user_id: int) -> None:
    """Undo a mute this protection put on; other mutes are not touched."""
    if user_id not in (await db.get_bio(chat_id))["muted"]:
        return
    try:
        await app.unban_chat_member(chat_id, user_id)
    except errors.RPCError as ex:
        logger.warning("Bio unmute failed in %s: %s", chat_id, type(ex).__name__)
        return await _need_rights(chat_id)
    await db.set_bio_user(chat_id, "muted", user_id, False)


async def approve(chat_id: int, user_id: int) -> None:
    await db.set_bio_user(chat_id, "approved", user_id, True)
    countdown = pending.pop((chat_id, user_id), None)
    if countdown:
        countdown.cancel()
    await lift(chat_id, user_id)


async def _countdown(chat_id: int, user_id: int, mention: str) -> None:
    await asyncio.sleep(APPROVE_WITHIN)
    pending.pop((chat_id, user_id), None)
    settings = await db.get_bio(chat_id)
    if not settings["on"] or user_id in settings["approved"]:
        return
    if not await can_mute(chat_id):  # delete only: nothing more to do
        return
    try:
        await app.restrict_chat_member(chat_id, user_id, types.ChatPermissions())
    except errors.RPCError as ex:
        logger.warning("Bio mute failed in %s: %s", chat_id, type(ex).__name__)
        return await _need_rights(chat_id)
    await db.set_bio_user(chat_id, "muted", user_id, True)
    if user_id in settings["approved"]:  # approved while the mute was going out
        return await lift(chat_id, user_id)
    await _say(
        chat_id,
        f"🔇 {mention} {font('has been muted. An admin can unmute with')} "
        f"<code>/bioapprove {user_id}</code>",
    )


@app.on_message(filters.group & filters.incoming & ~filters.service, group=-1)
async def _guard(_, m: types.Message):
    user = m.from_user
    # channel posts and anonymous admins have no profile to look at
    if not user or user.is_bot or m.sender_chat:
        return
    chat_id, key = m.chat.id, (m.chat.id, user.id)
    settings = await db.get_bio(chat_id)
    if not settings["on"] or user.id in settings["approved"]:
        return
    if user.id in app.sudoers or user.id in [getattr(c, "id", None) for c in userbot.clients]:
        return
    if monotonic() - admins_seen.get(key, -PROFILE_TTL) < PROFILE_TTL:
        return
    if user.id in await db.get_admins(chat_id):
        return

    reason = await violation(user.id)
    if not reason:
        return
    if await is_group_admin(chat_id, user.id):
        admins_seen[key] = monotonic()
        return

    try:
        await m.delete()
    except errors.RPCError as ex:
        logger.warning("Bio delete failed in %s: %s", chat_id, type(ex).__name__)
        await _need_rights(chat_id)
        return

    if key not in pending and user.id not in settings["approved"]:
        pending[key] = None  # claimed before any wait, so there is one warning
        mention = _mention(user.id, user.first_name)
        pending[key] = asyncio.create_task(_countdown(chat_id, user.id, mention))
        if await can_mute(chat_id):
            note = f"An admin can approve within {APPROVE_WITHIN} seconds, or you will be muted."
        else:
            note = f"An admin can approve you within {APPROVE_WITHIN} seconds."
        await _say(
            chat_id,
            f"🛡 <u><b>{font('Bio Link Protection')}</b></u>\n\n"
            f"{mention}, {font('your message was removed: there is ' + reason)}.\n"
            f"{font(note)}",
            delay=APPROVE_WITHIN,
            reply_markup=types.InlineKeyboardMarkup(
                [[buttons.ikb(text=font("Approve"), callback_data=f"bio ok {user.id}")]]
            ),
        )
    m.stop_propagation()  # a removed message runs no command


@app.on_callback_query(filters.regex(r"^bio ok \d+$") & ~app.bl_users)
async def _approve_button(_, query: types.CallbackQuery):
    chat_id = query.message.chat.id
    admin_id = query.from_user.id
    if admin_id not in app.sudoers and not await is_group_admin(chat_id, admin_id):
        return await query.answer(font("Only group admins can approve."), show_alert=True)

    await approve(chat_id, int(query.data.split()[2]))
    await query.answer(font("Approved."))
    try:
        await query.message.delete()
    except errors.RPCError:
        pass


async def sent_by_admin(m: types.Message) -> bool:
    # an anonymous admin writes as the group itself
    if m.sender_chat and m.sender_chat.id == m.chat.id:
        return True
    user = m.from_user
    return bool(
        user and (user.id in app.sudoers or await is_group_admin(m.chat.id, user.id))
    )


@app.on_message(filters.command("biolink") & filters.group & ~app.bl_users)
async def _toggle_command(_, m: types.Message):
    if not await sent_by_admin(m):
        return await utils.notice(m, font("Only group admins can do that."))

    choice = m.command[1].lower() if len(m.command) > 1 else None
    if choice not in ("on", "off"):
        state = "ON" if (await db.get_bio(m.chat.id))["on"] else "OFF"
        return await utils.notice(
            m, f"🛡 {font('Bio Link Protection is')} {state}.\n<code>/biolink on|off</code>"
        )
    if choice == "on" and not await has_rights(m.chat.id):
        return await utils.notice(
            m, font("Give me the Delete Messages admin right first.")
        )
    await db.set_bio(m.chat.id, choice == "on")
    await utils.notice(m, f"🛡 {font('Bio Link Protection is now')} {choice.upper()}.")


@app.on_message(
    filters.command(["bioapprove", "biounapprove"]) & filters.group & ~app.bl_users
)
async def _approve_command(_, m: types.Message):
    if not await sent_by_admin(m):
        return await utils.notice(m, font("Only group admins can do that."))

    user = await utils.extract_user(m)
    if m.reply_to_message:
        user_id = user.id if user else None
    else:
        arg = m.command[1] if len(m.command) > 1 else ""
        user_id = user.id if user else int(arg) if arg.isdigit() else None
    if not user_id:
        return await utils.notice(
            m, font("Reply to the user, or give their @username or ID.")
        )

    mention = _mention(user_id, user.first_name if user else None)
    if m.command[0].lower() == "bioapprove":
        await approve(m.chat.id, user_id)
        return await utils.notice(m, f"✅ {mention} {font('is approved.')}")
    await db.set_bio_user(m.chat.id, "approved", user_id, False)
    await utils.notice(m, f"❌ {mention} {font('is no longer approved.')}")
