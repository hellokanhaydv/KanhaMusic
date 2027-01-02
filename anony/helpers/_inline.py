# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from pyrogram import enums, types

from anony import app, config, lang
from anony.core import emoji
from anony.core.lang import lang_codes


# callback data (or its start) -> button emoji, the longest match wins
CALLBACK_ICONS = {
    "cancel_dl": "❌", "help": "❓", "help back": "🔙", "help home": "🔙",
    "help close": "❌", "help playback": "🎵", "help controls": "🎛",
    "help playlists": "📂", "help admins": "👮", "help general": "📌",
    "help sudoers": "👑", "help channel": "📢", "help vclogger": "🎙",
    "help bio": "🛡", "help joinreq": "🙋",
    "help investigator": "🕵️", "help antispam": "🛡", "help analytics": "📊",
    "help adminpanel": "⚙️", "help page 2": "➡️", "help page 1": "🔙",
    "panel": "⚙️", "prot": "🛡", "prot endraid": "✅", "gs": "📊", "gs close": "❌",
    "inv": "🕵️", "inv close": "❌", "adm": "✅", "panel close": "❌", "panel home": "🔙", "join ok": "✅", "join no": "❌",
    "vclog on": "✅", "vclog off": "❌", "controls status": "📊",
    "controls force": "▶️", "controls pause": "⏸", "controls resume": "▶️",
    "settings": "⚙️", "settings play": "👮", "settings delete": "🗑",
    "settings bio": "🛡", "settings join": "🙋", "bio ok": "✅",
    "lang_change": "🌐", "language": "🌐",
}


HELP_PAGES = {
    1: ["playback", "controls", "playlists", "admins",
        "general", "sudoers", "channel", "vclogger"],
    2: ["bio", "joinreq", "investigator", "antispam", "analytics", "adminpanel"],
}


class Inline:
    def __init__(self):
        self.ikm = types.InlineKeyboardMarkup

    def _icon_for(self, url: str = None, callback_data: str = None, **kwargs) -> str:
        if callback_data:
            matches = [k for k in CALLBACK_ICONS if callback_data.startswith(k)]
            return CALLBACK_ICONS[max(matches, key=len)] if matches else "✨"
        if not url:
            return "📋"  # copy button
        if "startgroup" in url:
            return "➕"
        if url == config.SUPPORT_CHAT:
            return "👥"
        if url == config.SUPPORT_CHANNEL:
            return "📢"
        if url == getattr(app, "owner_url", None):
            return "👑"
        return "🎬"  # song link

    def ikb(
        self, text: str, premium: bool = True, **kwargs
    ) -> types.InlineKeyboardButton:
        """Every button gets an emoji that suits what it does."""
        return self.icon_button(text, self._icon_for(**kwargs), premium, **kwargs)

    def cancel_dl(self, text) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, callback_data="cancel_dl")]])

    def icon_button(
        self, text: str, icon: str, premium: bool = True, **kwargs
    ) -> types.InlineKeyboardButton:
        """Button with a premium emoji icon, or a plain emoji without the pack."""
        # channels and inline results can't show premium emoji, so they get none
        text = emoji.plain(text) or text
        icon_id = emoji.icon(icon) if premium else None
        if premium and not icon_id:  # no pack loaded
            text = f"{icon} {text}"
        return types.InlineKeyboardButton(
            text=text,
            icon_custom_emoji_id=icon_id,
            style=enums.ButtonStyle.PRIMARY,
            **kwargs,
        )

    def progress(self, media, length: int = 12) -> str:
        def fmt(sec: int) -> str:
            m, sec = divmod(int(sec), 60)
            h, m = divmod(m, 60)
            return f"{h}:{m:02}:{sec:02}" if h else f"{m:02}:{sec:02}"

        total = media.duration_sec
        played = min(media.time, total)
        pos = min(int(played / total * length), length - 1)
        bar = "—" * pos + "●" + "—" * (length - pos - 1)
        return f"{fmt(played)} {bar} {fmt(total)}"

    def controls(
        self,
        chat_id: int,
        status: str = None,
        remove: bool = False,
    ) -> types.InlineKeyboardMarkup:
        from anony import db, queue

        keyboard = []
        premium = chat_id not in emoji.channels
        if not status and not remove:
            media = queue.get_current(chat_id)
            if media and media.compact and media.duration_sec:
                status = self.progress(media)
        if status:
            keyboard.append(
                [
                    self.ikb(
                        text=status,
                        premium=premium,
                        callback_data=f"controls status {chat_id}",
                    )
                ]
            )

        if not remove:
            enabled = chat_id in db.autoplay
            auto = (
                "ᴛᥲρ ᴛ᧐ ᧐ff ᥲᥙᴛ᧐ρᥣᥲy: ✅"
                if enabled
                else "ᴛᥲρ ᴛ᧐ ᧐ᥒ ᥲᥙᴛ᧐ρᥣᥲy: ❌"
            )
            keyboard.append(
                [
                    self.icon_button(
                        auto, "🔁", premium, callback_data=f"autoplay {chat_id}"
                    )
                ]
            )
            keyboard.append(
                [
                    self.icon_button(
                        "Sᥙρρ᧐rᴛ", "👥", premium, url=config.SUPPORT_CHAT
                    ),
                    self.icon_button(
                        "Sκiρ",
                        "⏭",
                        premium,
                        callback_data=f"controls skip {chat_id}",
                    ),
                ]
            )
        return self.ikm(keyboard)

    def help_markup(
        self, _lang: dict, back: bool = False, page: int = 1
    ) -> types.InlineKeyboardMarkup:
        if back:
            rows = [
                [
                    self.ikb(text=_lang["back"], callback_data=f"help back {page}"),
                    self.ikb(text=_lang["close"], callback_data="help close"),
                ]
            ]
        else:
            cbs = HELP_PAGES[page]
            buttons = [
                self.ikb(text=_lang[f"cat_{cb}"], callback_data=f"help {cb}")
                for cb in cbs
            ]
            rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
            if page == 1:
                rows.append([self.ikb(text=_lang["next_page"], callback_data="help page 2")])
            else:
                rows.append([self.ikb(text=_lang["prev_page"], callback_data="help page 1")])
            rows.append([self.ikb(text=_lang["back"], callback_data="help home")])

        return self.ikm(rows)

    def lang_markup(self, _lang: str) -> types.InlineKeyboardMarkup:
        langs = lang.get_languages()

        buttons = [
            self.ikb(
                text=f"{name} ({code}) {'✔️' if code == _lang else ''}",
                callback_data=f"lang_change {code}",
            )
            for code, name in langs.items()
        ]
        rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
        return self.ikm(rows)

    def ping_markup(self, text: str) -> types.InlineKeyboardMarkup:
        return self.ikm([[self.ikb(text=text, url=config.SUPPORT_CHAT)]])

    def play_queued(
        self, chat_id: int, item_id: str, _text: str
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=_text,
                        premium=chat_id not in emoji.channels,
                        callback_data=f"controls force {chat_id} {item_id}",
                    )
                ]
            ]
        )

    def queue_markup(
        self, chat_id: int, _text: str, playing: bool
    ) -> types.InlineKeyboardMarkup:
        _action = "pause" if playing else "resume"
        button = self.ikb(
            text=_text,
            premium=chat_id not in emoji.channels,
            callback_data=f"controls {_action} {chat_id} q",
        )
        return self.ikm([[button]])

    def settings_markup(
        self, lang: dict, admin_only: bool, cmd_delete: bool, language: str, chat_id: int,
        bio: bool = False, join: bool = True,
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=lang["play_mode"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(
                        text="ON" if admin_only else "OFF", callback_data="settings play"
                    ),
                ],
                [
                    self.ikb(
                        text=lang["cmd_delete"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(
                        text="ON" if cmd_delete else "OFF", callback_data="settings delete"
                    ),
                ],
                [
                    self.ikb(
                        text=lang["language"] + " ➜",
                        callback_data="settings",
                    ),
                    self.ikb(text=lang_codes[language], callback_data="language"),
                ],
                [
                    self.ikb(
                        text=f"Bi᧐ Liᥒκ Pr᧐ᴛᥱᥴᴛi᧐ᥒ: {'ON' if bio else 'OFF'}",
                        callback_data="settings bio",
                    )
                ],
                [
                    self.ikb(
                        text=f"J᧐iᥒ Rᥱqᥙᥱsᴛs: {'ON' if join else 'OFF'}",
                        callback_data="settings join",
                    )
                ],
                [self.ikb(text="Aɗⲙiᥒ Pᥲᥒᥱᥣ", callback_data="panel home")],
                [self._support_button(chat_id not in emoji.channels)],
            ]
        )

    def _support_button(self, premium: bool) -> types.InlineKeyboardButton:
        """Support link without a style, so it stays white next to the blue toggles."""
        icon_id = emoji.icon("👥") if premium else None
        text = "Sᥙρρ᧐rᴛ" if icon_id or not premium else "👥 Sᥙρρ᧐rᴛ"
        return types.InlineKeyboardButton(
            text=text, icon_custom_emoji_id=icon_id, url=config.SUPPORT_CHAT
        )

    def start_key(
        self, lang: dict, private: bool = False
    ) -> types.InlineKeyboardMarkup:
        return self.ikm(
            [
                [
                    self.ikb(
                        text=lang["add_me"],
                        url=f"https://t.me/{app.username}?startgroup=true",
                    )
                ],
                [
                    self.ikb(text=lang["support"], url=config.SUPPORT_CHAT),
                    self.ikb(text=lang["update"], url=config.SUPPORT_CHANNEL),
                ],
                [
                    self.ikb(text=lang["help"], callback_data="help"),
                    self.ikb(text=lang["owner"], url=app.owner_url),
                ],
            ]
        )

    def yt_key(self, link: str) -> types.InlineKeyboardMarkup:
        # used by inline query results, which can't carry custom emoji
        return self.ikm(
            [
                [
                    self.ikb(text="❐", premium=False, copy_text=link),
                    self.ikb(text="Y᧐ᥙᴛᥙδᥱ", premium=False, url=link),
                ],
            ]
        )
