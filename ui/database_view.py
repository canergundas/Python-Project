"""Veritabanı sayfası: tablo, pano, takvim, liste ve galeri görünümleri."""
import wx
import wx.grid

from core.database import TITLE, DatabaseStore, parse_value, show_value
from ui.calendar_view import CalendarView
from ui.card_list import CardList, ColumnHeading
from ui.dialogs import ask, ask_text, show_error
from ui.filter_bar import FilterBar
from ui.gallery import Gallery
from ui.menu import show_menu
from ui.table import Table, tag_color
from ui.theme import GAP, THEME, color_scrollbar
from ui.widgets import FlatButton, ui_font

VIEW_NAMES = [("Tablo", "table"), ("Pano", "board"), ("Takvim", "calendar"), ("Liste", "list"), ("Galeri", "gallery")]
TYPE_NAMES = [("Metin", "text"), ("Sayı", "number"), ("Seçim", "select"), ("Çoklu seçim", "multi_select"),
              ("Tarih", "date"), ("Onay kutusu", "checkbox")]
CHOICES = ("select", "multi_select")    # seçenekleri olan türler
SIDE = 24            # sayfanın yan boşluğu
COLUMN_WIDTH = 260
UNTITLED = "Başlıksız"


class DatabaseView(wx.Panel):
    def __init__(self, parent, store, on_open, on_change, page_icons=dict, images=None):
        """page_icons(): simgesi olan sayfalar, {id: emoji}. images: galeri kapakları için core/images.py'nin Images'i."""
        super().__init__(parent)
        self.store, self.on_open, self.on_change, self.page_icons = store, on_open, on_change, page_icons
        self.images = images
        self.data = DatabaseStore(store.db)
        self.theme = THEME
        self.page_id = None
        self.database = None
        self.rows = []       # ekrandaki satırlar, ekrandaki sırayla
        self.lists = []      # liste görünümünde bir, panoda sütun sayısı kadar (kutu, satırlar, seçenek)
        self.pressed = None  # panoda fareyle basılan (kutu, sıra)

        self.toolbar = wx.BoxSizer(wx.HORIZONTAL)
        self.tabs = [self.button(name, view, lambda view=view: self.set_view(view)) for name, view in VIEW_NAMES]
        self.toolbar.AddStretchSpacer()
        self.filter_button = self.button("", "filter", self.open_filters, "Filtre")
        self.sort_button = self.button("", "sort", self.open_sorts, "Sırala")
        self.more_button = self.button("", "more", self.settings_menu, "Görünüm ayarları")
        self.new_button = self.button("Yeni", "", self.new_row, kind="primary")
        self.buttons = self.tabs + [self.filter_button, self.sort_button, self.more_button, self.new_button]
        self.line = wx.Panel(self, size=(-1, 1))
        self.filter_bar = FilterBar(self)    # açık olan sıralama ve filtreler

        self.grid = Table(self, lambda r: self.open_row(self.rows[r].id), self.option_menu)
        self.property_button = self.grid.add_property
        self.property_button.Bind(wx.EVT_BUTTON, lambda e: self.property_menu())
        self.grid.add_row.Bind(wx.EVT_BUTTON, lambda e: self.new_row())
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.on_label_click)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.on_label_menu)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, lambda e: self.row_menu(self.rows[e.GetRow()]))
        self.board = wx.ScrolledWindow(self)    # liste görünümü de tek sütunlu bir pano gibi kurulur
        self.board.SetScrollRate(20, 0)
        self.calendar = CalendarView(self, lambda row: self.open_row(row.id), self.new_row_on, self.set_day, self.row_menu)
        self.gallery = Gallery(self, self.open_row, self.new_row, self.row_menu)
        self.message = wx.StaticText(self)
        self.message.SetFont(ui_font())

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.toolbar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.line, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        sizer.AddSpacer(GAP)
        sizer.Add(self.filter_bar, 0, wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.message, 0, wx.LEFT | wx.RIGHT, SIDE)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
        for window in (self.board, self.calendar, self.gallery):
            sizer.Add(window, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, SIDE)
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
        return ask_text(self, title, value)

    def confirm(self, message):
        return ask(self, message, "Sil")

    def show_error(self, message):
        show_error(self, message)

    def popup(self, items, point=None):
        show_menu(self, items, point)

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
        if view == "calendar" and not database.date_property():
            self.message.SetLabel("Takvim için bir Tarih özelliği ekleyin.")
        self.message.Show(bool(self.message.GetLabel()))
        self.grid.Show(view == "table")
        self.board.Show(view in ("list", "board"))
        self.calendar.Show(view == "calendar" and database.date_property() is not None)
        self.gallery.Show(view == "gallery")
        self.lists = []
        self.board.DestroyChildren()
        for tab, (name, tab_view) in zip(self.tabs, VIEW_NAMES):
            tab.active = tab_view == view
        self.filter_bar.fill(database)
        if view == "table":
            self.grid.fill([database.property(TITLE)] + database.properties, self.rows, self.page_icons())
        elif view == "list":
            self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
            self.add_list(self.rows, None, [self.card(row) for row in self.rows])
        elif view == "board":
            self.fill_board()
        elif view == "calendar":
            self.calendar.fill(lambda year, month: self.database.month(self.rows, year, month), self.page_icons())
        elif view == "gallery":
            covers = self.images.covers(self.page_id) if self.images else {}
            self.gallery.fill(self.rows, [self.card(row) for row in self.rows], self.data.previews(self.page_id),
                              lambda id: self.images.load(covers[id]) if id in covers else None)
        self.apply_theme()
        self.Layout()
        self.board.FitInside()

    def card(self, row, skip=None):
        """Liste satırı ya da pano kartı: başlık ve dolu değerler."""
        values = []
        for p in self.database.properties:
            value = row.value(p.id)
            if p.id != skip and value and p.type == "multi_select":
                values += [(option, tag_color(p, option)) for option in value.split("\n")]
            elif p.id != skip and value:
                text = "✓ " + p.name if p.type == "checkbox" else show_value(p, value)
                values.append((text, tag_color(p, value) if p.type == "select" else ""))
        return row.title or UNTITLED, values, self.page_icons().get(row.id) or "page"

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
        for window in self.buttons + self.filter_bar.chips + [self.grid, self.calendar, self.gallery] + list(self.board.GetChildren()):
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
        self.row_added(row_id)

    def new_row_on(self, day):
        """Takvimde günün "+" düğmesi."""
        row_id = self.store.add_page(self.page_id, "")
        self.data.set_value(self.page_id, row_id, self.database.date_property().id, day.isoformat())
        self.row_added(row_id)

    def set_day(self, row, day):
        self.data.set_value(self.page_id, row.id, self.database.date_property().id, day.isoformat())
        self.changed()

    def row_added(self, row_id):
        self.on_change()
        self.changed()
        if not any(row.id == row_id for row in self.database.visible_rows(self.data.rows(self.page_id))):
            self.show_error("Yeni satır filtreye uymadığı için gizli.")

    def settings_menu(self):
        self.commit()
        items = [("Özellik ekle", self.type_items(), "add")]
        selects = [p for p in self.database.properties if p.type == "select"]
        if selects:
            items.append(("Panoyu grupla", [(p.name, lambda p=p: self.set_group(p)) for p in selects], "board"))
        dates = [p for p in self.database.properties if p.type == "date"]
        if dates:
            items.append(("Takvimin tarihi", [(p.name, lambda p=p: self.set_date(p)) for p in dates], "calendar"))
        self.popup(items)

    def open_filters(self):
        self.commit()
        self.filter_bar.filter_menu()

    def open_sorts(self):
        self.commit()
        self.filter_bar.sort_menu()

    def property_menu(self):
        self.commit()
        self.popup(self.type_items())

    def type_items(self):
        return [(name, lambda t=type: self.add_property(t), type) for name, type in TYPE_NAMES]

    def add_property(self, type):
        name = (self.ask_text("Özellik adı") or "").strip()
        if not name:
            return
        options = None
        if type in CHOICES:
            text = self.ask_text("Seçenekler (virgülle ayırın)")
            if text is None:
                return
            options = split_options(text)
        self.database.add_property(name, type, options)
        self.save()

    # --- Özellik ve satır menüleri ---

    def header_menu(self, property):
        items = [("Adını değiştir", lambda: self.rename_property(property), "edit")]
        if property.type in CHOICES:
            items.append(("Seçenekleri düzenle", lambda: self.edit_options(property), "list"))
            items.append(("Seçeneği yeniden adlandır",
                          [(option, lambda o=option: self.rename_option(property, o)) for option in property.options], "edit"))
        if property.type == "select":
            items.append(("Panoyu buna göre grupla", lambda: self.set_group(property), "board"))
        items += [None, ("Özelliği sil", lambda: self.delete_property(property), "trash")]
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

    def set_date(self, property):
        self.database.date = property.id
        self.save()

    def delete_property(self, property):
        if self.confirm(f"'{property.name}' özelliği ve bütün değerleri silinsin mi?"):
            self.data.remove_property(self.page_id, self.database, property.id)
            self.changed()

    def row_menu(self, row):
        self.commit()
        items = [("Aç", lambda: self.open_row(row.id), "page")]
        group = self.database.group_property()
        if self.database.view == "board" and group:
            items.append(("Taşı", [(option or f"{group.name} yok", lambda o=option: self.move(row.id, o))
                                   for option in group.options + [""]], "right"))
        items += [None, ("Sil", lambda: self.delete_row(row), "trash")]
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

    def option_menu(self, r, c):
        """Seçim hücresinin menüsü. Çoklu seçimde her seçenek ayrı açılıp kapanır."""
        self.commit()
        row, property = self.rows[r], self.grid.columns[c]
        chosen = [option for option in row.value(property.id).split("\n") if option]

        def choose(option):
            if property.type == "select" or not option:
                value = option
            else:
                value = "\n".join(o for o in property.options if (o in chosen) != (o == option))    # varsa çıkar, yoksa ekler
            self.data.set_value(self.page_id, row.id, property.id, value)
            self.changed()

        def add():
            option = (self.ask_text("Yeni seçenek") or "").strip()
            if "," in option:
                self.show_error("Seçenek adında virgül olamaz.")
            elif option:
                property.options = list(dict.fromkeys(property.options + [option]))
                self.data.save(self.page_id, self.database)
                if option not in chosen:
                    choose(option)

        items = [(option + "\t✓" * (option in chosen), lambda option=option: choose(option), ("tag", tag_color(property, option)))
                 for option in property.options]
        items += [None] * bool(items) + [("Yeni seçenek…", add, "add")]
        if chosen:
            items.append(("Temizle", lambda: choose(""), "close"))
        cell = self.grid.CellToRect(r, c)    # klavyeden de açıldığı için farenin yeri değil, hücrenin altı
        self.popup(items, self.grid.GetGridWindow().ClientToScreen(self.grid.CalcScrolledPosition(cell.GetBottomLeft())))

    def on_label_click(self, event):
        c = event.GetCol()
        if c < 0:
            event.Skip()
            return
        self.commit()
        id = self.grid.columns[c].id
        following = {((id, False),): [(id, True)], ((id, True),): []}    # artan, azalan, sırasız
        self.filter_bar.set_sorts(following.get(tuple(self.database.sorts), [(id, False)]))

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
