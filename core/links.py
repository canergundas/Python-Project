"""Links between pages.

A link is a block of type "page"; its target is in the block's extra column.
"""

import json
import sqlite3


def fold(text: str) -> str:
    """For searching: ignores case and treats the Turkish letters İ, I and ı as i."""
    return text.replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def backlinks(db: sqlite3.Connection, page_id: int) -> list[tuple[int, str]]:
    """The pages that link to this page: list of (id, title)."""
    links = db.execute(
        "SELECT page.id, page.title, block.extra FROM block JOIN page ON page.id = block.page_id "
        "WHERE block.type = 'page' AND page.deleted = 0 AND page.id != ? ORDER BY page.title",
        (page_id,),
    )
    found = [
        (source_id, title)
        for source_id, title, extra in links
        if json.loads(extra).get("page") == page_id
    ]
    return list(dict.fromkeys(found))  # a page with two links is listed once
