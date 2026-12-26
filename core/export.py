"""Exports the whole workspace as nested folders and Markdown files.

Knows nothing about the interface.
"""

from pathlib import Path

from core.document import Block
from core.images import Images
from core.markdown import to_markdown
from core.password import PasswordStore
from core.store import Store

FORBIDDEN = '\\/:*?"<>|'


def safe_name(title: str) -> str:
    """Makes a file name that is safe on Windows and Mac from a page title."""
    cleaned = "".join(
        "_" if ch in FORBIDDEN or ord(ch) < 32 else ch for ch in (title or "").strip()
    )
    return cleaned.rstrip(". ") or "Untitled"


def unique_name(base: str, used: set[str]) -> str:
    """Makes 'Name (2)', 'Name (3)' for names that clash in the same folder."""
    name = base
    n = 2
    while name.lower() in used:
        name = f"{base} ({n})"
        n += 1
    used.add(name.lower())
    return name


def export_all(store: Store, folder: str | Path, locks: PasswordStore | None = None) -> int:
    """Writes all pages that are not deleted (or locked) as a folder tree of .md files.

    Returns the number of pages.
    """
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    images = Images(store.db)

    by_parent: dict[int | None, list[tuple[int, str]]] = {}
    for page_id, parent_id, title, _status in store.pages():
        by_parent.setdefault(parent_id, []).append((page_id, title))

    def write_level(parent_id: int | None, directory: Path) -> int:
        count = 0
        used: set[str] = set()
        for page_id, title in by_parent.get(parent_id, ()):
            if locks is not None and locks.locked_ancestor(page_id) is not None:
                continue
            name = unique_name(safe_name(title), used)
            blocks = store.load_blocks(page_id)
            (directory / f"{name}.md").write_text(
                to_markdown(title.strip() or "Untitled", blocks),
                encoding="utf-8",
            )
            _write_images(blocks, images, directory)
            count += 1
            if by_parent.get(page_id):
                sub = directory / name
                sub.mkdir(exist_ok=True)
                count += write_level(page_id, sub)
        return count

    return write_level(None, root)


def _write_images(blocks: list[Block], images: Images, directory: Path) -> None:
    img_dir = None
    for block in blocks:
        if block.type != "image" or not block.image:
            continue
        data = images.load(block.image)
        if data is None:
            continue
        if img_dir is None:
            img_dir = directory / "images"
            img_dir.mkdir(exist_ok=True)
        target = img_dir / block.image
        if not target.exists():
            target.write_bytes(data)
