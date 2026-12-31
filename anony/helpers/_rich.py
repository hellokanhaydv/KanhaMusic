# Song details as a Telegram rich message: a heading, a table and the credit.


import re

from pyrogram import types


def card(text: str) -> types.InputRichMessage:
    """Lay out the usual song details text: heading, "label: value" lines and
    an optional blockquote at the end."""
    text = re.sub(
        r'<emoji id="?(\d+)"?>([^<]*)</emoji>',
        r'<tg-emoji emoji-id="\1">\2</tg-emoji>',
        text,
    )
    text = re.sub(r"<a href=([^\s\">]+)>", r'<a href="\1">', text)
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
