# Telegram premium (custom) emoji from public emoji packs.
# Telegram shows them only if the bot owner has Telegram Premium.


import re

from pyrogram import raw, types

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
# any emoji: a flag, a keycap, or a pictograph with its skin tone and joined parts
_ONE = (
    "[\U0001f000-\U0001faff\u203c\u2049\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b"
    "\u2328\u23cf\u23e9-\u23f3\u23f8-\u23fa\u24c2\u25aa\u25ab\u25b6\u25c0\u25fb-\u25fe"
    "\u2600-\u2604\u260e\u2611\u2614\u2615\u2618\u261d\u2620\u2622\u2623\u2626\u262a"
    "\u262e\u262f\u2638-\u263a\u2640\u2642\u2648-\u2653\u265f\u2660\u2663\u2665\u2666"
    "\u2668\u267b\u267e\u267f\u2692-\u2697\u2699\u269b\u269c\u26a0\u26a1\u26a7\u26aa"
    "\u26ab\u26b0\u26b1\u26bd\u26be\u26c4\u26c5\u26c8\u26ce\u26cf\u26d1\u26d3\u26d4"
    "\u26e9\u26ea\u26f0-\u26f5\u26f7-\u26fa\u26fd\u2702\u2705\u2708-\u270d\u270f"
    "\u2712\u2714\u2716\u271d\u2721\u2728\u2733\u2734\u2744\u2747\u274c\u274e"
    "\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27a1\u27b0\u27bf\u2934\u2935"
    "\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55\u3030\u303d\u3297\u3299]"
    "[\ufe0f\U0001f3fb-\U0001f3ff]*"
)
EMOJI = (
    "[\U0001f1e6-\U0001f1ff]{2}|[0-9#*]\ufe0f?\u20e3|"
    f"{_ONE}(?:\u200d{_ONE})*"
)
# left alone: a premium emoji already in place, code, and the tags themselves.
# ♡ ➜ ❏ are not emoji, but get one too
_SWAP = re.compile(
    rf"(<(emoji|tg-emoji|code|pre)\b[^>]*>.*?</\2>|<[^>]*>)|({EMOJI}|[♡➜❏])",
    re.S,
)
# an emoji, plain or premium, with the space that follows it
_DROP = re.compile(rf"(?:<(emoji|tg-emoji)\b[^>]*>.*?</\1>|{EMOJI}) ?")

_pack: list[tuple[str, int]] = []
# Telegram shows no custom emoji in channels, so their buttons use plain ones
channels: set[int] = set()


def premium(emoji: str) -> str:
    """Return a premium version of an emoji: the pick, one that stands for the
    same emoji, or sparkles. Only without any pack is it the emoji itself."""
    if not _pack:
        return emoji
    key = re.sub("[\ufe0f\U0001f3fb-\U0001f3ff]", "", emoji)

    def by_id(doc_id):
        return next((item for item in _pack if item[1] == doc_id), None)

    found = (
        by_id(PICKS.get(key))
        or next((i for i in _pack if i[0].replace("\ufe0f", "") == key), None)
        or by_id(PICKS["✨"])
        or _pack[0]
    )
    return f'<emoji id="{found[1]}">{found[0]}</emoji>'


def icon(emoji: str) -> str | None:
    """Custom emoji id to show on a button, or None if the pack has none."""
    tag = premium(emoji)
    return tag.split('"')[1] if tag != emoji else None


def alt(doc_id: str) -> str | None:
    """The plain emoji a custom emoji stands in for."""
    return next((alt for alt, i in _pack if str(i) == str(doc_id)), None)


def remove(text: str) -> str:
    """Drop emoji altogether, with the space that follows each."""
    return _DROP.sub("", text)


def plain(text: str) -> str:
    """For pop-up alerts and other plain text, which can't show premium emoji."""
    return remove(text).strip()


_answer = types.CallbackQuery.answer


async def _answer_plain(query, text: str = None, *args, **kwargs):
    return await _answer(query, plain(text) if text else text, *args, **kwargs)


types.CallbackQuery.answer = _answer_plain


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
