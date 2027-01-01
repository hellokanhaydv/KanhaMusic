# Telegram premium (custom) emoji from a public emoji pack.
# Telegram shows them only if the bot owner has Telegram Premium.


import re

from pyrogram import raw

from anony import app, config, lang, logger

# message key -> emoji put in front of it (None: only swap the ones inside)
ICONS = {
    "start_pm": "👋", "start_gp": "👋", "start_settings": "⚙️",
    "help_menu": None, "h_playback": "🎵", "h_controls": "🎛",
    "h_playlists": "📂", "h_admins": "👮", "h_general": "📌", "h_sudoers": "👑",
    "play_searching": "🔎", "play_downloading": "📥", "play_media": "🎶",
    "play_queued": "📝", "play_next": "⏭", "play_paused": "⏸",
    "play_resumed": "▶️", "play_skipped": "⏭", "play_replayed": "🔁",
    "play_stopped": "⏹", "playlist_queued": "📝", "queue_curr": "🎧",
    "pl_title": "📂", "pinging": "⏳", "ping_pong": "🏓", "stats_user": "📊",
    "auto_promo": "🔥", "h_channel": "📢", "h_vclogger": None, "h_bio": None, "h_joinreq": None, "play_again": "🔁",
    "cplay_usage": "ℹ️", "play_usage": "ℹ️", "cplay_need_admin": "⚠️",
    "admin_required": "⚠️", "play_admin": "👮", "user_no_perms": "🚫",
    "not_playing": "🔇", "play_already_paused": "⚠️", "play_not_paused": "⚠️",
    "play_duration_limit": "⏳", "play_queue_full": "📛", "play_invite": "📨",
    "play_invite_error": "❌", "play_not_found": "❌", "play_banned": "🚫",
    "error_no_audio": "❌", "error_no_call": "❌", "error_no_file": "❌",
    "error_tg_server": "❌", "error_rtmp": "❌", "pl_queued": "📝",
    "pl_empty": "📂", "pl_nothing": "📂",
}
# Channel Play help: command or setup step -> emoji in front of that line
CHANNEL_LINES = {
    "/cplay ": "🎵", "/cplayforce": "⚡", "/cpause": "⏸", "/cresume": "▶️",
    "/cskip": "⏭", "/cstop": "⏹", "1.": "🎙", "2.": "👮", "3.": "✅",
}
INLINE = ("🎙", "🥀", "🎧", "🎋", "⁉️", "ℹ️", "🎶", "✅", "✨")

_pack: list[tuple[str, int]] = []
# Telegram shows no custom emoji in channels, so their buttons use plain ones
channels: set[int] = set()


def premium(emoji: str) -> str:
    """Return the pack's version of an emoji, or the emoji itself without a pack."""
    if not _pack:
        return emoji
    plain = emoji.replace("\ufe0f", "")
    alt, doc_id = next(
        (item for item in _pack if item[0].replace("\ufe0f", "") == plain),
        # not in the pack: use a fixed pick so each spot always looks the same
        _pack[sum(map(ord, plain)) % len(_pack)],
    )
    return f'<emoji id="{doc_id}">{alt}</emoji>'


def icon(emoji: str) -> str | None:
    """Custom emoji id to show on a button, or None without a pack."""
    if not _pack:
        return None
    return premium(emoji).split('"')[1]


def alt(doc_id: str) -> str | None:
    """The plain emoji a custom emoji stands in for."""
    return next((alt for alt, i in _pack if str(i) == str(doc_id)), None)


def plain(text: str) -> str:
    """Drop premium emoji tags for pop-up alerts, which are plain text."""
    return re.sub(r"</?emoji[^>]*>", "", text)


def remove(text: str) -> str:
    """Drop premium emoji altogether, with the space that follows each."""
    return re.sub(r"<emoji[^>]*>[^<]*</emoji> ?", "", text)


def details(text: str) -> str:
    """Put an emoji in front of the title, duration and requester lines, which
    follow the heading of the song details."""
    head, *lines = [line for line in text.split("\n") if line]
    lines = [
        f"{premium(icon)} {line}" for icon, line in zip(("🎵", "⏳", "👤"), lines)
    ]
    return "\n\n".join((head, "\n".join(lines)))


def channel_help(text: str) -> str:
    lines = text.split("\n")
    for i, line in enumerate(lines):
        for start, icon in CHANNEL_LINES.items():
            if line.startswith(start):
                lines[i] = f"{premium(icon)} {line}"
                break
    return "\n".join(lines)


def decorate(text: str) -> str:
    for emoji in INLINE:
        if emoji in text:
            text = text.replace(emoji, premium(emoji))
    return text


async def load() -> None:
    try:
        result = await app.invoke(
            raw.functions.messages.GetStickerSet(
                stickerset=raw.types.InputStickerSetShortName(
                    short_name=config.EMOJI_PACK
                ),
                hash=0,
            )
        )
        _pack.extend(
            (attr.alt, doc.id)
            for doc in result.documents
            for attr in doc.attributes
            if isinstance(attr, raw.types.DocumentAttributeCustomEmoji)
        )
    except Exception as ex:
        logger.warning(f"Premium emoji pack not loaded: {type(ex).__name__}")

    if not _pack:
        return

    for strings in lang.languages.values():
        for key, icon in ICONS.items():
            text = decorate(strings[key])
            if key == "h_channel":
                text = channel_help(text)
            strings[key] = f"{premium(icon)} {text}" if icon else text
    logger.info(f"Loaded {len(_pack)} premium emoji.")
