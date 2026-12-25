# Telegram premium (custom) emoji from a public emoji pack.
# Telegram shows them only if the bot owner has Telegram Premium.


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
    "auto_promo": "🔥",
}
INLINE = ("🥀", "🎧", "🎋", "⁉️", "ℹ️", "🎶", "✅", "✨")

_pack: list[tuple[str, int]] = []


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
            strings[key] = f"{premium(icon)} {text}" if icon else text
    logger.info(f"Loaded {len(_pack)} premium emoji.")
