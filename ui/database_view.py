"""Veritabanı sayfası: tablo, liste ve pano görünümleri."""
import wx
import wx.grid

from core.database import TITLE, DatabaseStore, parse_value, show_value
from ui.card_list import CardList, draw_tag, draw_text
from ui.theme import BODY_FONT, GAP, LIGHT, color_scrollbar, face

VIEW_NAMES = [("Tablo", "table"), ("Liste", "list"), ("Pano", "board")]
TYPE_NAMES = [("Metin", "text"), ("Sayı", "number"), ("Seçim", "select"), ("Tarih", "date"), ("Onay kutusu", "checkbox")]
COMMON = [("içerir", "contains"), ("eşittir", "is"), ("boş", "is empty"), ("boş değil", "is not empty")]
COMPARE = [("küçüktür", "<"), ("büyüktür", ">")]
UNTITLED = "Başlıksız"
TAG_COLORS = ("red_back", "yellow_back", "green_back", "blue_back", "purple_back", "orange_back", "pink_back", "brown_back")
ROW_HEIGHT = 30


def tag_color(property, value):
    """Seçeneğin sırasına göre renk; silinmiş seçenek gri."""
    if value not in property.options:
        return "gray_back"
    return TAG_COLORS[property.options.index(value) % len(TAG_COLORS)]


class TagRenderer(wx.grid.GridCellRenderer):
    """Tabloda seçim değerini renkli etiket olarak çizer."""

    def __init__(self, view, property):
        super().__init__()
        self.view, self.property = view, property

    def Draw(self, grid, attr, dc, rect, row, col, selected):
        theme, value = self.view.theme, grid.GetCellValue(row, col)
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(theme["select" if selected else "back"]))
        dc.DrawRectangle(rect)
        if value:
            dc.SetFont(attr.GetFont())
            dc.SetTextForeground(theme["text"])
            draw_tag(dc, value, rect.Deflate(4, 3), theme[tag_color(self.property, value)])

    def GetBestSize(self, grid, attr, dc, row, col):
        return dc.GetTextExtent(grid.GetCellValue(row, col)) + wx.Size(20, 8)

    def Clone(self):
        return TagRenderer(self.view, self.property)


class DatabaseView(wx.Panel):
    def __init__(self, parent, store, on_open, on_change):
        super().__init__(parent)
        self.SetFont(wx.Font(wx.FontInfo(10).FaceName(face(BODY_FONT))))
        self.store, self.on_open, self.on_change = store, on_open, on_change
        self.data = DatabaseStore(store.db)
        self.theme = LIGHT
        self.page_id = None
        self.database = None
        self.rows = []       # ekrandaki satırlar, ekrandaki sırayla
        self.columns = []    # tablonun sütunlarındaki özellikler
        self.lists = []      # liste görünümünde bir, panoda sütun sayısı kadar (kutu, satırlar, seçenek)
        self.pressed = None  # panoda fareyle basılan (kutu, sıra)

        self.toolbar = wx.BoxSizer(wx.HORIZONTAL)
        self.view_choice = wx.Choice(self, choices=[name for name, view in VIEW_NAMES])
        self.view_choice.Bind(wx.EVT_CHOICE, self.on_view)
        self.toolbar.Add(self.view_choice, 0, wx.RIGHT, 8)
        self.filter_button = self.button("Filtre", self.filter_menu)
        self.sort_button = self.button("Sırala", self.sort_menu)
        self.property_button = self.button("+ Özellik", self.property_menu)
        self.new_button = self.button("+ Yeni", self.new_row)

        self.grid = wx.grid.Grid(self, style=wx.WANTS_CHARS | wx.BORDER_NONE)
        self.grid.CreateGrid(0, 0)
        self.grid.SetRowLabelSize(40)
        self.grid.SetColLabelSize(ROW_HEIGHT)
        self.grid.SetDefaultRowSize(ROW_HEIGHT)
        self.grid.SetDefaultCellFont(self.GetFont())
        self.grid.SetLabelFont(self.GetFont())
        self.grid.SetDefaultCellAlignment(wx.ALIGN_LEFT, wx.ALIGN_CENTRE)
        self.grid.DisableDragRowSize()
        # Başlıkların çerçevesini Windows açık renk çizer; bu yüzden başlıkları kendimiz çiziyoruz.
        for window in (self.grid.GetGridColLabelWindow(), self.grid.GetGridRowLabelWindow(), self.grid.GetGridCornerLabelWindow()):
            window.Bind(wx.EVT_PAINT, self.on_paint_labels)
        self.grid.Bind(wx.EVT_SIZE, self.on_grid_size)
        wx.grid.GridCellBoolEditor.UseStringValues("1", "")
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_LEFT_CLICK, self.on_label_click)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_LEFT_DCLICK, self.on_label_dclick)
        self.grid.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.on_label_menu)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, lambda e: self.row_menu(self.rows[e.GetRow()]))
        self.board = wx.ScrolledWindow(self)    # liste görünümü de tek sütunlu bir pano gibi kurulur
        self.board.SetScrollRate(20, 0)
        self.message = wx.StaticText(self)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.toolbar, 0, wx.ALL, GAP)
        sizer.Add(self.message, 0, wx.ALL, GAP)
        sizer.Add(self.grid, 1, wx.EXPAND)
        sizer.Add(self.board, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self.refresh()

    def button(self, label, action):
        button = wx.Button(self, label=label, size=(90, 28), style=wx.BORDER_NONE)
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
        for child in self.toolbar.GetChildren():
            child.GetWindow().Enable(database is not None)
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
        if database:
            self.view_choice.SetSelection([v for name, v in VIEW_NAMES].index(view))
            self.filter_button.SetLabel("Filtre ✓" if database.filter else "Filtre")
            self.sort_button.SetLabel("Sırala ✓" if database.sort else "Sırala")
        if view == "table":
            self.fill_grid()
        elif view == "list":
            self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
            self.add_list("", self.rows, None, [self.card(row) for row in self.rows])
        elif view == "board":
            self.fill_board()
        self.apply_theme()
        self.Layout()
        self.board.FitInside()

    def fill_grid(self):
        grid, database = self.grid, self.database
        cursor = grid.GetGridCursorRow(), grid.GetGridCursorCol()
        if grid.GetNumberRows():
            grid.DeleteRows(0, grid.GetNumberRows())
        if grid.GetNumberCols():
            grid.DeleteCols(0, grid.GetNumberCols())
        self.columns = [database.property(TITLE)] + database.properties
        grid.AppendCols(len(self.columns))
        grid.AppendRows(len(self.rows))
        for c, property in enumerate(self.columns):
            arrow = ""
            if database.sort and database.sort[0] == property.id:
                arrow = " ▼" if database.sort[1] else " ▲"
            grid.SetColLabelValue(c, property.name + arrow)
        self.fit_columns()
        for r, row in enumerate(self.rows):
            for c, property in enumerate(self.columns):
                stored = row.value(property.id)
                if property.type == "checkbox":
                    grid.SetCellEditor(r, c, wx.grid.GridCellBoolEditor())
                    grid.SetCellRenderer(r, c, wx.grid.GridCellBoolRenderer())
                    grid.SetCellValue(r, c, stored)
                    continue
                if property.type == "select":
                    choices = [""] + property.options
                    if stored not in choices:    # seçeneği silinmiş değer kaybolmasın
                        choices.append(stored)
                    grid.SetCellEditor(r, c, wx.grid.GridCellChoiceEditor(choices))
                    grid.SetCellRenderer(r, c, TagRenderer(self, property))
                grid.SetCellValue(r, c, stored if property.id == TITLE else show_value(property, stored))
        if self.rows and cursor[0] >= 0:
            grid.SetGridCursor(min(cursor[0], len(self.rows) - 1), min(cursor[1], len(self.columns) - 1))

    def fit_columns(self):
        """Sütunlar pencereye sığacak kadar daralır, kalan genişlik ada verilir."""
        free = self.grid.GetClientSize().width - self.grid.GetRowLabelSize()
        others = len(self.columns) - 1
        width = max(90, min(140, (free - 200) // max(others, 1)))
        for c in range(len(self.columns)):
            self.grid.SetColSize(c, width if c else max(160, free - width * others))

    def on_grid_size(self, event):
        event.Skip()
        if self.grid.GetNumberCols():
            self.fit_columns()

    def on_paint_labels(self, event):
        grid, window = self.grid, event.GetEventObject()
        dc = wx.PaintDC(window)
        dc.SetBackground(wx.Brush(self.theme["code"]))
        dc.Clear()
        dc.SetFont(grid.GetLabelFont())
        dc.SetTextForeground(self.theme["text"])
        left, top = grid.CalcScrolledPosition(0, 0)    # sayfa kaydırıldıysa eksi değerler
        if window == grid.GetGridColLabelWindow():
            for c in range(grid.GetNumberCols()):
                draw_text(dc, grid.GetColLabelValue(c), wx.Rect(left + grid.GetColLeft(c) + 4, 0, grid.GetColSize(c) - 8, ROW_HEIGHT))
        elif window == grid.GetGridRowLabelWindow():
            for r in range(grid.GetNumberRows()):
                dc.DrawLabel("↗", wx.Rect(0, top + r * ROW_HEIGHT, grid.GetRowLabelSize(), ROW_HEIGHT), wx.ALIGN_CENTRE)

    def card(self, row, skip=None):
        """Liste satırı ya da pano kartı: başlık ve dolu değerler."""
        values = []
        for p in self.database.properties:
            value = row.value(p.id)
            if p.id != skip and value:
                values.append((f"{p.name}: {show_value(p, value)}", tag_color(p, value) if p.type == "select" else ""))
        if self.database.view == "list" and values:    # listede yer geniş, hepsi tek satırda
            values = [(" · ".join(text for text, color in values), "")]
        return row.title or UNTITLED, values

    def fill_board(self):
        self.board.SetSizer(wx.BoxSizer(wx.HORIZONTAL))
        group = self.database.group_property()
        if not group:
            return
        for option, rows in self.database.groups(self.rows):
            name = option or f"{group.name} yok"
            self.add_list(f"{name} ({len(rows)})", rows, option, [self.card(row, group.id) for row in rows])

    def add_list(self, heading, rows, option, cards):
        column = wx.BoxSizer(wx.VERTICAL)
        if heading:
            column.Add(wx.StaticText(self.board, label=heading.replace("&", "&&")), 0, wx.ALL, 4)
        box = CardList(self.board, cards)
        column.Add(box, 1, wx.EXPAND)
        board = self.database.view == "board"
        self.board.GetSizer().Add(column, 0 if board else 1, wx.EXPAND | wx.ALL, 4)
        if board:
            box.SetMinSize((220, -1))
            box.Bind(wx.EVT_LEFT_DOWN, self.on_press)
            box.Bind(wx.EVT_LEFT_UP, self.on_release)
            box.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self.on_capture_lost)
        else:
            box.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.open_selected(box))
        box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        box.Bind(wx.EVT_CONTEXT_MENU, self.on_context)
        self.lists.append((box, rows, option))

    def set_theme(self, theme):
        self.theme = theme
        self.apply_theme()
        self.Refresh()

    def apply_theme(self):
        theme, grid = self.theme, self.grid
        for window in [self] + list(self.GetChildren()) + list(self.board.GetChildren()):
            button = isinstance(window, wx.Button)
            window.SetBackgroundColour(theme["button" if button else "back"])
            window.SetForegroundColour(theme["button_text" if button else "text"])
        self.message.SetForegroundColour(theme["faint"])
        self.new_button.SetForegroundColour(theme["accent"])
        for window in self.board.GetChildren():
            if isinstance(window, wx.StaticText):
                window.SetForegroundColour(theme["accent"])
            else:
                window.set_theme(theme)
        for window in (self.board, grid, self.view_choice):
            color_scrollbar(window, theme)
        grid.SetDefaultCellBackgroundColour(theme["back"])
        grid.SetDefaultCellTextColour(theme["text"])
        grid.SetGridLineColour(theme["line"])
        grid.SetCellHighlightColour(theme["accent"])
        grid.SetSelectionBackground(theme["select"])
        grid.SetSelectionForeground(theme["text"])
        grid.ForceRefresh()

    # --- Araç çubuğu ---

    def on_view(self, event):
        self.commit()
        self.database.view = VIEW_NAMES[self.view_choice.GetSelection()][1]
        self.save()

    def new_row(self):
        self.commit()
        row_id = self.store.add_page(self.page_id, "")
        self.on_change()
        self.changed()
        if not any(row.id == row_id for row in self.database.visible_rows(self.data.rows(self.page_id))):
            self.show_error("Yeni satır filtreye uymadığı için gizli.")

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
        self.popup([(name, lambda t=type: self.add_property(t)) for name, type in TYPE_NAMES])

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
        row, property = self.rows[r], self.columns[c]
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
        property_id, sort = self.columns[c].id, self.database.sort
        if not sort or sort[0] != property_id:
            self.set_sort((property_id, False))
        else:
            self.set_sort(None if sort[1] else (property_id, True))

    def on_label_dclick(self, event):
        if event.GetRow() >= 0:
            self.open_row(self.rows[event.GetRow()].id)

    def on_label_menu(self, event):
        if event.GetRow() >= 0:
            self.row_menu(self.rows[event.GetRow()])
        elif event.GetCol() > 0:    # ilk sütun başlık; silinemez
            self.commit()
            self.header_menu(self.columns[event.GetCol()])

    # --- Liste ve pano olayları ---

    def rows_of(self, box):
        return next(rows for other, rows, option in self.lists if other == box)

    def open_selected(self, box):
        i = box.GetSelection()
        if i != wx.NOT_FOUND:
            self.open_row(self.rows_of(box)[i].id)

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
        if box.GetSelection() != wx.NOT_FOUND:
            self.row_menu(self.rows_of(box)[box.GetSelection()])

    def on_press(self, event):
        box = event.GetEventObject()
        i = box.row_at(event.GetPosition())
        self.pressed = (box, i) if i != wx.NOT_FOUND else None
        if self.pressed and not box.HasCapture():
            box.CaptureMouse()    # bırakma olayı kutunun dışında da ona gelsin
        event.Skip()

    def on_capture_lost(self, event):
        self.pressed = None

    def on_release(self, event):
        event.Skip()
        if event.GetEventObject().HasCapture():
            event.GetEventObject().ReleaseMouse()
        if not self.pressed:
            return
        (source, i), self.pressed = self.pressed, None
        point = source.ClientToScreen(event.GetPosition())
        row = self.rows_of(source)[i]
        for box, rows, option in self.lists:
            if box.GetScreenRect().Contains(point):
                if box != source:
                    self.move(row.id, option)
                elif box.row_at(event.GetPosition()) == i:
                    self.open_row(row.id)


def split_options(text):
    return list(dict.fromkeys(part.strip() for part in text.split(",") if part.strip()))
