"""Seçim ve Çoklu seçim değerlerinin menüsü; tablo hücresi ve satır sayfasındaki özellikler kullanır."""
from ui.table import tag_color


def option_items(view, property, stored, on_set, on_new):
    """view: ask_text ve show_error kullanılır. on_set(saklanacak yazı); on_new(): özelliğe seçenek eklendi, kaydedin."""
    chosen = [option for option in stored.split("\n") if option]

    def choose(option):
        if property.type == "select":
            on_set(option)
        else:    # seçiliyse çıkar, değilse ekler
            on_set("\n".join(o for o in property.options if (o in chosen) != (o == option)))

    def add():
        option = (view.ask_text("Yeni seçenek") or "").strip()
        if "," in option:
            view.show_error("Seçenek adında virgül olamaz.")
        elif option:
            property.options = list(dict.fromkeys(property.options + [option]))
            on_new()
            if option not in chosen:
                choose(option)

    items = [(option + "\t✓" * (option in chosen), lambda option=option: choose(option), ("tag", tag_color(property, option)))
             for option in property.options]
    items += [None] * bool(items) + [("Yeni seçenek…", add, "add")]
    if chosen:
        items.append(("Temizle", lambda: on_set(""), "close"))
    return items
