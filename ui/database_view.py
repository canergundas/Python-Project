"""Veritabanı sayfası: tablo, liste ve pano görünümleri."""
import wx
import wx.grid

from core.database import TITLE, DatabaseStore, parse_value, show_value
from ui.card_list import CardList, ColumnHeading
from ui.table import Table, tag_color
from ui.theme import DARK, GAP, color_scrollbar
from ui.widgets import FlatButton, ui_font

VIEW_NAMES = [("Tablo", "table"), ("Pano", "board"), ("Liste", "list")]
TYPE_NAMES = [("Metin", "text"), ("Sayı", "number"), ("Seçim", "select"), ("Tarih", "date"), ("Onay kutusu", "checkbox")]
COMMON = [("içerir", "contains"), ("eşittir", "is"), ("boş", "is empty"), ("boş değil", "is not empty")]
COMPARE = [("küçüktür", "<"), ("büyüktür", ">")]
SIDE = 24            # sayfanın yan boşluğu
COLUMN_WIDTH = 260
UNTITLED = "Başlıksız"


class DatabaseView(wx.Panel):
    def __init__(self, parent, store, on_open, on_change):
        super().__init__(parent)
        self.store, self.on_open, self.on_change = store, on_open, on_change
        self.data = DatabaseStore(store.db)
        self.theme = DARK
        self.page_id = None
        self.database = None
        self.rows = []       # ekrandaki satırlar, ekrandaki sırayla
        self.lists = []      # liste görünümünde bir, panoda sütun sayısı kadar (kutu, satırlar, seçenek)
        self.pressed = None  # panoda fareyle basılan (kutu, sıra)

        self.toolbar = wx.BoxSizer(wx.HORIZONTAL)
        self.tabs = [self.button(name, view, lambda view=view: self.set_view(view)) for name, view in VIEW_NAMES]
        self.toolbar.AddStretchSpacer()
        self.filter_button = self.button("", "filter", self.filter_menu, "Filtre")
        self.sort_button = self.button("", "sort", self.sort_menu, "Sırala")
        self.more_button = self.button("", "more", self.settings_menu, "Görünüm ayarları")
        self.new_button = self.button("Yeni", "", self.new_row, kind="primary")
        self.buttons = self.tabs + [self.filter_button, self.sort_button, self.more_button, self.new_button]
        self.line = wx.Panel(self, size=(-1, 1))
        self.chips = wx.BoxSizer(wx.HORIZONTAL)    # açık olan sıralama ve filtre
        self.sort_chip = FlatButton(self, kind="chip")
        self.filter_chip = FlatButton(self, kind="chip")
        for chip, action in ((self.sort_chip, self.sort_menu), (self.filter_chip, self.filter_menu)):
            chip.Bind(wx.EVT_BUTTON, lambda e, action=action: action())
            self.chips.Add(chip, 0, wx.RIGHT | wx.BOTTOM, GAP)

        self.grid = Table(self, lambda r: self.open_row(self.rows[r].id))
        self.property_button = self.grid.add_property
        self.property_button.Bind(wx.EVT_BUTTON, lambda e: self.property_menu())
        self.grid.add_row.Bind(wx.EVT_BUTTON, lambda e: self.new_row())
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.on_label_click)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.on_label_menu)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, lambda e: self.row_menu(self.rows[e.GetRow()]))
        self.board = wx.ScrolledWindow(self)    # liste görünümü de tek sütunlu bir pano gibi kurulur
        self.board.SetScrollRate(20, 0)
        self.message = wx.StaticText(self)
        self.message.SetFont(ui_font())

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.toolbar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.line, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.chips, 0, wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.message, 0, wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.board, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        self.SetSizer(sizer)
        self.refresh()

    def button(self, label, icon, action, tip="", kind=""):
        button = FlatButton(self, label, icon, kind)
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda e: action())
        self.toolbar.Add(button, 0, wx.RIGHT, 4)
        return button

    # --- Testlerin yerine geçtiği pencereler ---

    def ask_text(self, title, value=""):
        with wx.TextEntryDialog(self, title, "Veritabanı", value) as dialog:
            return dialog.GetValue() if dialog.ShowModal() == wx.ID_OK else None

    def confirm(self, message):
        return wx.MessageBox(message, "Veritabanı", wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) == wx.YES

    def show_error(self, message):
        wx.MessageBox(message, "Veritabanı", wx.OK | wx.ICON_ERROR, self)

    def popup(self, items):
        """items: (ad, işlev) ya da alt menü için (ad, items)."""
        menu = wx.Menu()
        self.fill_menu(menu, menu, items)
        self.PopupMenu(menu)
        menu.Destroy()

    def fill_menu(self, root, menu, items):
        for label, action in items:
            label = label.replace("&", "&&")
            if callable(action):
                item = menu.Append(wx.ID_ANY, label)
                root.Bind(wx.EVT_MENU, lambda e, action=action: action(), item)
            else:
                submenu = wx.Menu()
                self.fill_menu(root, submenu, action)
                menu.AppendSubMenu(submenu, label)

    # --- Gösterme ---

    def show(self, page_id):
        self.commit()    # yarım kalan hücre eski sayfaya yazılsın
        self.page_id = page_id
        self.database = self.data.load(page_id)
        self.refresh()

    def commit(self):
        """Açık hücre düzenlemesini kaydeder; pencere kapanmadan önce de çağrılmalı."""
        if self.grid.IsCellEditControlEnabled():
            self.grid.DisableCellEditControl()

    def changed(self):
        # Olayı gönderen pencere yenilemede silinebilir; olay bittikten sonra yenile.
        wx.CallAfter(self.refresh)

    def save(self):
        self.data.save(self.page_id, self.database)
        self.changed()

    def refresh(self):
        if not self:    # pencere, bekleyen yenilemeden önce kapanmış olabilir
            return
        self.commit()
        database = self.database
        for button in self.buttons:
            button.Enable(database is not None)
        view = database.view if database else None
        self.rows = database.visible_rows(self.data.rows(self.page_id)) if database else []
        self.message.SetLabel("" if database else "Bu sayfa bir veritabanı değil.")
        if view == "board" and not database.group_property():
            self.message.SetLabel("Pano için bir Seçim özelliği ekleyin.")
        self.message.Show(bool(self.message.GetLabel()))
        self.grid.Show(view == "table")
        self.board.Show(view in ("list", "board"))
        self.lists = []
        self.board.DestroyChildren()
        for tab, (name, tab_view) in zip(self.tabs, VIEW_NAMES):
            tab.active = tab_view == view
        for chip, text in ((self.sort_chip, self.sort_text()), (self.filter_chip, self.filter_text())):
            chip.set_label(text)
            chip.Show(bool(text))
        if view == "table":
            self.grid.fill([database.property(TITLE)] + database.properties, self.rows)
        elif view == "list":
            self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
            self.add_list(self.rows, None, [self.card(row) for row in self.rows])
        elif view == "board":
            self.fill_board()
        self.apply_theme()
        self.Layout()
        self.board.FitInside()

    def sort_text(self):
        """Açık sıralamanın etiketi; yoksa boş metin."""
        sort = self.database and self.database.sort
        property = sort and self.database.property(sort[0])
        return ("↓ " if sort[1] else "↑ ") + property.name if property else ""

    def filter_text(self):
        filter = self.database and self.database.filter
        property = filter and self.database.property(filter[0])
        if not property:
            return ""
        _, operator, value = filter
        if property.type == "checkbox":
            return f"{property.name}: " + ("işaretli" if value else "işaretsiz")
        name = next(name for name, op in COMMON + COMPARE if op == operator)
        return f"{property.name} {name} {value if operator == 'contains' else show_value(property, value)}".strip()

    def card(self, row, skip=None):
        """Liste satırı ya da pano kartı: başlık ve dolu değerler."""
        values = []
        for p in self.database.properties:
            value = row.value(p.id)
            if p.id != skip and value:
                text = "✓ " + p.name if p.type == "checkbox" else show_value(p, value)
                values.append((text, tag_color(p, value) if p.type == "select" else ""))
        return row.title or UNTITLED, values

    def fill_board(self):
        self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
        group = self.database.group_property()
        if not group:
            return
        for option, rows in self.database.groups(self.rows):
            heading = ColumnHeading(self.board, option or f"{group.name} yok", tag_color(group, option) if option else "back", len(rows))
            self.add_list(rows, option, [self.card(row, group.id) for row in rows], heading)

    def add_list(self, rows, option, cards, heading=None):
        """Panoda bir sütun (heading ile), liste görünümünde bütün sayfa."""
        column = wx.BoxSizer(wx.VERTICAL)
        box = CardList(self.board, cards, flat=not heading, add=True)
        if heading:
            column.Add(heading, 0, wx.EXPAND | wx.BOTTOM, 4)
            box.SetMinSize((COLUMN_WIDTH, -1))
            box.Bind(wx.EVT_MOTION, self.on_drag)
            box.Bind(wx.EVT_LEFT_UP, self.on_release)
            box.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self.on_capture_lost)
        else:
            box.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.open_selected(box))
        column.Add(box, 1, wx.EXPAND)
        self.board.GetSizer().Add(column, 0 if heading else 1, wx.EXPAND | wx.RIGHT, 12 if heading else 0)
        box.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        box.Bind(wx.EVT_CONTEXT_MENU, self.on_context)
        self.lists.append((box, rows, option))

    def set_theme(self, theme):
        self.theme = theme
        self.apply_theme()
        self.Refresh()

    def apply_theme(self):
        theme = self.theme
        for window in (self, self.board, self.message):
            window.SetBackgroundColour(theme["back"])
        self.message.SetForegroundColour(theme["faint"])
        self.line.SetBackgroundColour(theme["line"])
        for window in self.buttons + [self.sort_chip, self.filter_chip, self.grid] + list(self.board.GetChildren()):
            window.set_theme(theme)
        color_scrollbar(self.board, theme)

    # --- Araç çubuğu ---

    def set_view(self, view):
        self.commit()
        self.database.view = view
        self.save()

    def new_row(self, option=""):
        """option: panoda hangi sütunun altından açıldıysa o seçenek."""
        self.commit()
        row_id = self.store.add_page(self.page_id, "")
        if option:
            self.data.set_value(self.page_id, row_id, self.database.group_property().id, option)
        self.on_change()
        self.changed()
        if not any(row.id == row_id for row in self.database.visible_rows(self.data.rows(self.page_id))):
            self.show_error("Yeni satır filtreye uymadığı için gizli.")

    def settings_menu(self):
        self.commit()
        items = [("Özellik ekle", self.type_items())]
        selects = [p for p in self.database.properties if p.type == "select"]
        if selects:
            items.append(("Panoyu grupla", [(p.name, lambda p=p: self.set_group(p)) for p in selects]))
        self.popup(items)

    def filter_menu(self):
        self.commit()
        items = []
        for property in [self.database.property(TITLE)] + self.database.properties:
            items.append((property.name, self.operator_items(property)))
        items.append(("Filtreyi kaldır", lambda: self.set_filter(None)))
        self.popup(items)

    def operator_items(self, property):
        def choose(operator, value=""):
            return lambda: self.set_filter((property.id, operator, value))

        if property.type == "checkbox":
            return [("işaretli", choose("is", "1")), ("işaretsiz", choose("is"))]
        items = []
        for name, operator in COMMON + (COMPARE if property.type in ("number", "date") else []):
            if operator.startswith("is "):
                items.append((name, choose(operator)))
            elif property.type == "select" and operator == "is":
                items.append((name, [(option, choose(operator, option)) for option in property.options]))
            else:
                items.append((name, lambda p=property, o=operator: self.ask_filter(p, o)))
        return items

    def ask_filter(self, property, operator):
        text = self.ask_text(f"{property.name}: aranan değer")
        if text is None or not text.strip():
            return
        text = text.strip()
        if operator != "contains":    # "içerir" değerin bir parçasını arar
            try:
                text = parse_value(property, text)
            except ValueError as error:
                self.show_error(str(error))
                return
        self.set_filter((property.id, operator, text))

    def set_filter(self, value):
        self.database.filter = value
        self.save()

    def sort_menu(self):
        self.commit()
        items = [(p.name, [("Artan", lambda i=p.id: self.set_sort((i, False))),
                           ("Azalan", lambda i=p.id: self.set_sort((i, True)))])
                 for p in [self.database.property(TITLE)] + self.database.properties]
        items.append(("Sıralamayı kaldır", lambda: self.set_sort(None)))
        self.popup(items)

    def set_sort(self, value):
        self.database.sort = value
        self.save()

    def property_menu(self):
        self.commit()
        self.popup(self.type_items())

    def type_items(self):
        return [(name, lambda t=type: self.add_property(t)) for name, type in TYPE_NAMES]

    def add_property(self, type):
        name = (self.ask_text("Özellik adı") or "").strip()
        if not name:
            return
        options = None
        if type == "select":
            text = self.ask_text("Seçenekler (virgülle ayırın)")
            if text is None:
                return
            options = split_options(text)
        self.database.add_property(name, type, options)
        self.save()

    # --- Özellik ve satır menüleri ---

    def header_menu(self, property):
        items = [("Adını değiştir", lambda: self.rename_property(property))]
        if property.type == "select":
            items.append(("Seçenekleri düzenle", lambda: self.edit_options(property)))
            items.append(("Seçeneği yeniden adlandır",
                          [(option, lambda o=option: self.rename_option(property, o)) for option in property.options]))
            items.append(("Panoyu buna göre grupla", lambda: self.set_group(property)))
        items.append(("Özelliği sil", lambda: self.delete_property(property)))
        self.popup(items)

    def rename_property(self, property):
        name = (self.ask_text("Özellik adı", property.name) or "").strip()
        if name:
            property.name = name
            self.save()

    def edit_options(self, property):
        text = self.ask_text("Seçenekler (virgülle ayırın)", ", ".join(property.options))
        if text is not None:
            property.options = split_options(text)
            self.save()

    def rename_option(self, property, old):
        new = (self.ask_text("Seçeneğin yeni adı", old) or "").strip()
        if "," in new:
            self.show_error("Seçenek adında virgül olamaz.")
        elif new and new != old:
            self.data.rename_option(self.page_id, self.database, property.id, old, new)
            self.changed()

    def set_group(self, property):
        self.database.group = property.id
        self.save()

    def delete_property(self, property):
        if self.confirm(f"'{property.name}' özelliği ve bütün değerleri silinsin mi?"):
            self.data.remove_property(self.page_id, self.database, property.id)
            self.changed()

    def row_menu(self, row):
        self.commit()
        items = [("Aç", lambda: self.open_row(row.id))]
        group = self.database.group_property()
        if self.database.view == "board" and group:
            items.append(("Taşı", [(option or f"{group.name} yok", lambda o=option: self.move(row.id, o))
                                   for option in group.options + [""]]))
        items.append(("Sil", lambda: self.delete_row(row)))
        self.popup(items)

    def open_row(self, row_id):
        wx.CallAfter(self.on_open, row_id)

    def delete_row(self, row):
        if self.confirm(f"'{row.title or UNTITLED}' silinsin mi?"):
            self.store.trash_page(row.id)
            self.on_change()
            self.changed()

    def move(self, row_id, option):
        self.data.set_value(self.page_id, row_id, self.database.group_property().id, option)
        self.changed()

    # --- Tablo olayları ---

    def on_cell(self, event):
        r, c = event.GetRow(), event.GetCol()
        row, property = self.rows[r], self.grid.columns[c]
        text = self.grid.GetCellValue(r, c)
        if property.id == TITLE:
            self.store.rename_page(row.id, text.strip())
            self.on_change()
        else:
            try:
                value = parse_value(property, text)
            except ValueError as error:
                stored = row.value(property.id)
                self.grid.SetCellValue(r, c, show_value(property, stored))
                self.show_error(str(error))
                return
            self.data.set_value(self.page_id, row.id, property.id, value)
        self.changed()

    def on_label_click(self, event):
        c = event.GetCol()
        if c < 0:
            event.Skip()
            return
        self.commit()
        property_id, sort = self.grid.columns[c].id, self.database.sort
        if not sort or sort[0] != property_id:
            self.set_sort((property_id, False))
        else:
            self.set_sort(None if sort[1] else (property_id, True))

    def on_label_menu(self, event):
        if event.GetCol() > 0:    # ilk sütun başlık; silinemez
            self.commit()
            self.header_menu(self.grid.columns[event.GetCol()])

    # --- Liste ve pano olayları ---

    def list_of(self, box):
        """Kutunun (satırlar, seçenek) bilgisi."""
        return next((rows, option) for other, rows, option in self.lists if other == box)

    def open_selected(self, box):
        rows, option = self.list_of(box)
        i = box.GetSelection()
        if i == len(rows):    # "+ Yeni sayfa"
            self.new_row(option)
        elif i != wx.NOT_FOUND:
            self.open_row(rows[i].id)

    def on_key(self, event):
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.open_selected(event.GetEventObject())
        else:
            event.Skip()

    def on_context(self, event):
        box = event.GetEventObject()
        position = event.GetPosition()
        if position != wx.DefaultPosition:    # klavyeden açılınca seçili satır kullanılır
            box.SetSelection(box.row_at(box.ScreenToClient(position)))
        rows, option = self.list_of(box)
        if 0 <= box.GetSelection() < len(rows):
            self.row_menu(rows[box.GetSelection()])

    def on_press(self, event):
        box = event.GetEventObject()
        rows, option = self.list_of(box)
        i = box.row_at(event.GetPosition())
        if i == len(rows):
            self.new_row(option)
            return
        event.Skip()
        if i != wx.NOT_FOUND and self.database.view == "board":
            self.pressed = (box, i)
            if not box.HasCapture():
                box.CaptureMouse()    # bırakma olayı kutunun dışında da ona gelsin

    def on_drag(self, event):
        event.Skip()
        if self.pressed:
            target = self.list_at(event)
            for box, rows, option in self.lists:
                box.set_drop(box == target and box != self.pressed[0])

    def list_at(self, event):
        """Farenin altındaki sütunun kutusu ya da None."""
        point = event.GetEventObject().ClientToScreen(event.GetPosition())
        return next((box for box, rows, option in self.lists if box.GetScreenRect().Contains(point)), None)

    def end_drag(self):
        self.pressed = None
        for box, rows, option in self.lists:
            box.set_drop(False)

    def on_capture_lost(self, event):
        self.end_drag()

    def on_release(self, event):
        event.Skip()
        if event.GetEventObject().HasCapture():
            event.GetEventObject().ReleaseMouse()
        if not self.pressed:
            return
        source, i = self.pressed
        self.end_drag()
        target = self.list_at(event)
        row = self.list_of(source)[0][i]
        if target and target != source:
            self.move(row.id, self.list_of(target)[1])
        elif target and source.row_at(event.GetPosition()) == i:
            self.open_row(row.id)


def split_options(text):
    return list(dict.fromkeys(part.strip() for part in text.split(",") if part.strip()))
