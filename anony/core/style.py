# Every message the bot sends is shown bold inside a quote.
# Buttons and pop-up alerts are plain text in Telegram and stay as they are.


from pyrogram import enums, raw


def _outside(start: int, end: int, ranges: list) -> list[tuple[int, int]]:
    """Parts of start..end that no entity in ranges covers."""
    parts = []
    for item in sorted(ranges, key=lambda e: e.offset):
        if start < item.offset < end:
            parts.append((start, item.offset))
        start = max(start, item.offset + item.length)
    if start < end:
        parts.append((start, end))
    return parts


def bold_quote(text: str, entities: list | None) -> list:
    units = text.encode("utf-16-le")  # Telegram counts offsets in UTF-16
    total = len(units) // 2

    def blank(i: int) -> bool:
        return units[i * 2 : i * 2 + 2].decode("utf-16-le", "ignore").isspace()

    entities = [
        e for e in entities or [] if not isinstance(e, raw.types.MessageEntityBold)
    ]
    quotes = [
        e for e in entities if isinstance(e, raw.types.MessageEntityBlockquote)
    ]
    code = [
        e
        for e in entities
        if isinstance(e, (raw.types.MessageEntityCode, raw.types.MessageEntityPre))
    ]

    segments = [(q.offset, q.offset + q.length) for q in quotes]
    for start, end in _outside(0, total, quotes):
        while start < end and blank(start):
            start += 1
        while end > start and blank(end - 1):
            end -= 1
        if start < end:
            segments.append((start, end))
            entities.append(
                raw.types.MessageEntityBlockquote(offset=start, length=end - start)
            )

    for segment in segments:
        entities.extend(
            raw.types.MessageEntityBold(offset=start, length=end - start)
            for start, end in _outside(*segment, code)
        )

    # outer entities first, so that .html nests the quote around the bold text
    return sorted(
        entities,
        key=lambda e: (
            e.offset,
            -e.length,
            not isinstance(e, raw.types.MessageEntityBlockquote),
        ),
    )


def apply(client) -> None:
    """Style everything that goes through the client's text parser."""
    parse = client.parser.parse

    html = (None, enums.ParseMode.DEFAULT, enums.ParseMode.HTML)

    async def styled(text, mode=None):
        if mode in html and isinstance(text, str):
            from anony.core import emoji  # late: it needs the client being built

            text = emoji.decorate(text)
        result = await parse(text, mode)
        return {
            "message": result["message"],
            "entities": bold_quote(result["message"], result["entities"]) or None,
        }

    client.parser.parse = styled
