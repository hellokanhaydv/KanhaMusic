# Telegram premium (custom) emoji from public emoji packs.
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

# plain emoji -> the sticker that suits it, from vector_icons where it has one,
# else TgAndroidIcons; NewsEmoji has the pause, FlagsEmoji the flag
PICKS = {
    "👋": 5994750571041525522, "⚙": 5877260593903177342, "🎵": 5334665104677941170,
    "🎶": 5222472119295684375, "🎧": 6007938409857815902, "🎛": 5875431869842985304,
    "📂": 6017174676898321263, "👮": 5778423822940114949, "📌": 5796440171364749940,
    "👑": 5807868868886009920, "🔎": 5258396243666681152, "📥": 5877307202888273539,
    "📝": 5875462364110787088, "⏭": 5875506366050734240, "▶": 5775981206319402773,
    "⏹": 5778335621491723621, "🔁": 6005843436479975944, "⏳": 5258113901106580375,
    "🏓": 5843553939672274145, "⚡": 5219943216781995020, "📊": 5931472654660800739,
    "🔥": 5222148368955877900, "📢": 5771695636411847302, "ℹ": 5879785854284599288,
    "⚠": 5881702736843511327, "🚫": 5872829476143894491, "🔇": 5890838600433536921,
    "📛": 5775887550262546277, "📨": 5951665980273858529, "❌": 5778527486270770928,
    "✅": 5219899949281453881, "✔": 5825794181183836432, "🎙": 5897853622057700958,
    "🥀": 5967574255670399788, "🎋": 5967574255670399788, "⁉": 5220053623211305785,
    "❓": 5220053623211305785, "✨": 5222108309795908493, "👤": 5886412370347036129,
    "👥": 5942877472163892475, "🔙": 5877629862306385808, "🛡": 5931409969613116639,
    "🙋": 5906995262378741881, "🗑": 5879915802815107172, "🌐": 5879585266426973039,
    "📋": 5877301185639091664, "➕": 5775937998948404844, "🎬": 6005986106703613755,
    "🆔": 5936017305585586269,
    "⭐": 5258039825805624495, "♡": 5454249887690415056,
    "🕵": 5454371323595744068, "⏸": 5359543311897998264,
    "🇮🇳": 5445209411029050250, "🚨": 5881702736843511327,
    "➡": 5877468380125990242, "➜": 5877468380125990242,
    "❏": 6005909802314633125, "🔗": 5877465816030515018,
    "🤖": 5931415565955503486, "🗂": 5875462364110787088,
    "💬": 5886666250158870040, "🔨": 5875450995332353523,
    "🔊": 5890997763331591703, "🧹": 5845947563601041174,
    "📜": 5877597667231534929, "📈": 5994378914636500516,
    "🥇": 5794182096603847292, "🥈": 5794303034292968945,
    "🥉": 5794031944547178894,
}
# an emoji, or a premium one already in place, which is left alone
_SWAP = re.compile(
    r"(<(emoji|tg-emoji)\b[^>]*>.*?</\2>)|(" + "|".join(PICKS) + ")\ufe0f?"
)

_pack: list[tuple[str, int]] = []
# Telegram shows no custom emoji in channels, so their buttons use plain ones
channels: set[int] = set()


def premium(emoji: str) -> str:
    """Return the pack's version of an emoji, or the emoji itself without one."""
    key = emoji.replace("\ufe0f", "")
    picked = PICKS.get(key)
    found = next((item for item in _pack if item[1] == picked), None) or next(
        (item for item in _pack if item[0].replace("\ufe0f", "") == key), None
    )
    if not found:
        return emoji
    return f'<emoji id="{found[1]}">{found[0]}</emoji>'


def icon(emoji: str) -> str | None:
    """Custom emoji id to show on a button, or None if the pack has none."""
    tag = premium(emoji)
    return tag.split('"')[1] if tag != emoji else None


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
    """Swap every emoji in a message for the pack's version."""
    if not _pack:
        return text
    return _SWAP.sub(lambda m: m[1] or premium(m[3]), text)


async def load() -> None:
    for name in config.EMOJI_PACK.split(","):
        try:
            result = await app.invoke(
                raw.functions.messages.GetStickerSet(
                    stickerset=raw.types.InputStickerSetShortName(
                        short_name=name.strip()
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
            logger.warning(f"Emoji pack {name} not loaded: {type(ex).__name__}")

    if not _pack:
        return

    for strings in lang.languages.values():
        for key, icon in ICONS.items():
            text = decorate(strings[key])
            if key == "h_channel":
                text = channel_help(text)
            strings[key] = f"{premium(icon)} {text}" if icon else text
    logger.info(f"Loaded {len(_pack)} premium emoji.")
