"""⋮⋮ tutamağının ve biçim çubuğunun açtığı menülerin satırları."""
from ui.slash_menu import TYPES
from ui.theme import COLOR_NAMES


def row(name, value, now, action):
    """Şimdiki değerin yanında işaret durur."""
    return name + ("\t✓" if value == now else ""), lambda: action(value), ("block", value)


def type_items(now, on_type):
    return [row(name, value, now, on_type) for name, value in TYPES[:-1]]    # yazılı blok ayraca çevrilmez


def color_items(now, on_color):
    items = [("Yazı rengi", None), row("Varsayılan yazı", "", now, on_color)]
    items += [row(name + " yazı", value, now, on_color) for name, value in COLOR_NAMES]
    items += [("Arka plan rengi", None)]
    return items + [row(name + " arka plan", value + "_back", now, on_color) for name, value in COLOR_NAMES]


def block_items(type, color, count, on_type, on_color, on_duplicate, on_delete):
    """type ve color: bloğun şimdiki türü ve rengi. count: (kelime, karakter)."""
    return [
        ("Türe çevir", type_items(type, on_type), "turn"),
        ("Renk", color_items(color, on_color), "color"),
        None,
        ("Çoğalt\tCtrl+D", on_duplicate, "copy"),
        ("Sil\tDel", on_delete, "trash"),
        None,
        ("{} kelime, {} karakter".format(*count), None),
    ]
