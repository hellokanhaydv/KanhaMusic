# Song details as a Telegram rich message: a heading, a table and the credit.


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

    text = _tags(text).strip()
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


def card(text: str) -> types.InputRichMessage:
    """Lay out the usual song details text: heading, "label: value" lines and
    an optional blockquote at the end."""
    text = _tags(text)
    text, _, quote = text.partition("<blockquote>")
    head, *lines = [line for line in text.split("\n") if line.strip()]

    rows = ""
    for line in lines:
        label, found, value = line.partition(":</b>")
        if found:
            rows += f"<tr><td>{label}</b></td><td><b>{value.strip()}</b></td></tr>"
        else:
            rows += f'<tr><td colspan="2"><b>{line}</b></td></tr>'

    html = f"<h4>{head}</h4><table bordered striped>{rows}</table>"
    if quote:
        quote = quote.replace("</blockquote>", "")
        html += f"<blockquote><b>{quote}</b></blockquote>"
    return types.InputRichMessage(html=html)
