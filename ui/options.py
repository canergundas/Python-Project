"""The menu of Select and Multi-select values.

Used by table cells and the properties on the row page.
"""

from ui.table import tag_color


def option_items(view, prop, stored, on_set, on_new):
    """view: ask_text and show_error are used. on_set(text to store).

    on_new(): an option was added; saves the property and returns False if that failed.
    """
    chosen = [option for option in stored.split("\n") if option]

    def choose(option):
        if prop.type == "select":
            on_set(option)
        else:  # removes it if it is chosen, adds it otherwise
            on_set("\n".join(o for o in prop.options if (o in chosen) != (o == option)))

    def add():
        option = (view.ask_text("New option") or "").strip()
        if "," in option:
            view.show_error("An option name cannot contain a comma.")
        elif option:
            prop.options = list(dict.fromkeys(prop.options + [option]))
            if on_new() and option not in chosen:
                choose(option)

    items = [
        (
            option + "\t✓" * (option in chosen),
            lambda option=option: choose(option),
            ("tag", tag_color(prop, option)),
        )
        for option in prop.options
    ]
    items += [None] * bool(items) + [("New option…", add, "add")]
    if chosen:
        items.append(("Clear", lambda: on_set(""), "close"))
    return items
