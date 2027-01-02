# Messages laid out as Telegram rich messages.


import re

from pyrogram import types


def _tags(text: str) -> str:
    """Turn the client's HTML into the rich message flavour."""
    text = re.sub(
        r'<emoji id="?(\d+)"?>([^<]*)</emoji>',
        r'<tg-emoji emoji-id="\1">\2</tg-emoji>',
        text,
    )
    return re.sub(r"<a href=([^\s\">]+)>", r'<a href="\1">', text)


def page(text: str, media: str | None = None) -> types.InputRichMessage:
    """Any message: optional photo or video on top, a heading if the text
    starts with one, and the rest bold inside quotes."""
    html = ""
    if media:
        tag = "video" if media.split("?")[0].lower().endswith((".mp4", ".gif")) else "img"
        html = f'<{tag} src="{media}"></{tag}>' if tag == "video" else f'<img src="{media}"/>'

    from anony.core import emoji  # late: this is imported while the client is built

    text = _tags(emoji.decorate(text)).strip()
    head, _, rest = text.partition("\n")
    if "<u><b>" in head and head.endswith("</b></u>"):
        html += f"<h4>{head}</h4>"
        text = rest

    parts = re.split(r"<blockquote( expandable)?>(.*?)</blockquote>", text, flags=re.S)
    # parts: text, then (expandable, quoted, text) for every blockquote
    quotes = [("", parts[0])]
    for i in range(1, len(parts), 3):
        quotes += [(parts[i] or "", parts[i + 1]), ("", parts[i + 2])]

    for expandable, body in quotes:
        body = body.strip().replace("\n", "<br>")
        if body:
            html += f"<blockquote{expandable}><b>{body}</b></blockquote>"
    return types.InputRichMessage(html=html)
