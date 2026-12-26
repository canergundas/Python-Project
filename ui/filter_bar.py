"""The filter and sort menus of a database, and the chips that show the active ones."""
import wx

from core.database import TITLE, parse_value, show_value
from ui.theme import GAP
from ui.widgets import FlatButton

COMMON = [("contains", "contains"), ("does not contain", "does not contain"), ("is", "is"), ("is not", "is not"),
          ("is empty", "is empty"), ("is not empty", "is not empty")]
COMPARE = [("less than", "<"), ("greater than", ">")]


def property_icon(property):
    return "title" if property.id == TITLE else property.type


def sort_text(database, sort):
    property_id, descending = sort
    return ("↓ " if descending else "↑ ") + database.property(property_id).name


def filter_text(database, filter):
    property_id, operator, value = filter
    property = database.property(property_id)
    if property.type == "checkbox":
        return f"{property.name}: " + ("checked" if value else "unchecked")
    name = next(name for name, op in COMMON + COMPARE if op == operator)
    return f"{property.name} {name} {value if 'contain' in operator else show_value(property, value)}".strip()


class FilterBar(wx.WrapSizer):
    """Holds the chips and wraps them onto the next line; clicking one opens a menu to change or remove it."""

    def __init__(self, view):
        """view: DatabaseView; its database, save, popup, ask_text and show_error are used."""
        super().__init__(wx.HORIZONTAL, wx.REMOVE_LEADING_SPACES)
        self.view = view
        self.chips = []

    def fill(self, database):
        self.Clear(delete_windows=True)
        self.chips = []
        if not database:
            return
        for sorts, items, text, menu in ((True, database.sorts, sort_text, self.sort_chip_menu),
                                         (False, database.filters, filter_text, self.filter_chip_menu)):
            for n, item in enumerate(items):
                if database.property(item[0]):    # its property may have been deleted
                    chip = FlatButton(self.view, text(database, item), kind="chip")
                    chip.Bind(wx.EVT_BUTTON, lambda event, n=n, menu=menu: menu(n))
                    self.Add(chip, 0, wx.RIGHT | wx.BOTTOM, GAP)
                    self.chips.append(chip)

    def properties(self):
        database = self.view.database
        return [database.property(TITLE)] + database.properties

    # --- Sorting ---

    def sort_menu(self):
        items = [(p.name, self.direction_items(p), property_icon(p)) for p in self.properties()]
        if self.view.database.sorts:
            items += [None, ("Remove sorts", lambda: self.set_sorts([]), "trash")]
        self.view.popup(items)

    def direction_items(self, property):
        return [("Ascending", lambda: self.add_sort(property.id, False)), ("Descending", lambda: self.add_sort(property.id, True))]

    def add_sort(self, property_id, descending):
        """If the property is already sorted, its direction changes and its place stays; otherwise it is added at the end."""
        sorts = dict(self.view.database.sorts)
        sorts[property_id] = descending
        self.set_sorts(list(sorts.items()))

    def sort_chip_menu(self, n):
        sorts = self.view.database.sorts
        property = self.view.database.property(sorts[n][0])
        self.view.popup(self.direction_items(property) + [
            None, ("Remove this sort", lambda: self.set_sorts(sorts[:n] + sorts[n + 1:]), "trash")])

    def set_sorts(self, sorts):
        self.view.database.sorts = sorts
        self.view.save()

    # --- Filtering ---

    def filter_menu(self):
        items = [(p.name, self.operator_items(p, self.add_filter), property_icon(p)) for p in self.properties()]
        if self.view.database.filters:
            items += [None, ("Remove filters", lambda: self.set_filters([]), "trash")]
        self.view.popup(items)

    def add_filter(self, filter):
        self.set_filters(self.view.database.filters + [filter])

    def filter_chip_menu(self, n):
        filters = self.view.database.filters

        def replace(filter):
            self.set_filters(filters[:n] + [filter] + filters[n + 1:])

        property = self.view.database.property(filters[n][0])
        self.view.popup(self.operator_items(property, replace) + [
            None, ("Remove this filter", lambda: self.set_filters(filters[:n] + filters[n + 1:]), "trash")])

    def set_filters(self, filters):
        self.view.database.filters = filters
        self.view.save()

    def operator_items(self, property, on_choose):
        """on_choose((property id, operator, value))"""
        def choose(operator, value=""):
            return lambda: on_choose((property.id, operator, value))

        if property.type == "checkbox":
            return [("checked", choose("is", "1")), ("unchecked", choose("is"))]
        items = []
        for name, operator in COMMON + (COMPARE if property.type in ("number", "date") else []):
            if property.type == "multi_select" and operator in ("is", "is not"):    # "contains" is enough
                continue
            if operator in ("is empty", "is not empty"):
                items.append((name, choose(operator)))
            elif property.options and (property.type == "multi_select" or operator in ("is", "is not")):
                items.append((name, [(option, choose(operator, option)) for option in property.options]))
            else:
                items.append((name, lambda operator=operator: self.ask_value(property, operator, on_choose)))
        return items

    def ask_value(self, property, operator, on_choose):
        text = (self.view.ask_text(f"{property.name}: value to find") or "").strip()
        if not text:
            return
        if "contain" not in operator:    # "contains" searches for a part of the value
            try:
                text = parse_value(property, text)
            except ValueError as error:
                self.view.show_error(str(error))
                return
        on_choose((property.id, operator, text))
