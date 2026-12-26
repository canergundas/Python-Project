"""The rows of the menus opened by the ⋮⋮ handle and the format bar."""

from ui.slash_menu import TYPES
from ui.theme import COLOR_NAMES


def row(name, value, now, action):
    """The current value has a check mark next to it."""
    return name + ("\t✓" if value == now else ""), lambda: action(value), ("block", value)


def type_items(now, on_type):
    # A block with text is not turned into a divider
    return [row(name, value, now, on_type) for name, value in TYPES[:-1]]


def color_items(now, on_color):
    items = [("Text color", None), row("Default text", "", now, on_color)]
    items += [row(name + " text", value, now, on_color) for name, value in COLOR_NAMES]
    items += [("Background color", None)]
    return items + [
        row(name + " background", value + "_back", now, on_color) for name, value in COLOR_NAMES
    ]


def count_text(words, characters):
    return f"{words} words, {characters} characters"


def block_items(block_type, color, count, on_type, on_color, on_duplicate, on_delete):
    """block_type and color: the block's current type and color. count: (words, characters)."""
    return [
        ("Turn into", type_items(block_type, on_type), "turn"),
        ("Color", color_items(color, on_color), "color"),
        None,
        ("Duplicate\tCtrl+D", on_duplicate, "copy"),
        ("Delete\tDel", on_delete, "trash"),
        None,
        (count_text(*count), None),
    ]
