"""Bir sayfanın bloklarını gösterir; klavyeyi, odağı, seçimi ve sürüklemeyi yönetir."""
import io
import sys
from dataclasses import replace

import wx
from wx.lib.scrolledpanel import ScrolledPanel

from core.document import ATOMIC, Block, Document
from core.links import fold
from core.markdown import blocks_to_markdown, from_markdown
from core.page_look import Look
from core.styles import BOLD, CODE, DIGITS, ITALIC, STRIKE, UNDERLINE, fill, letter_color
from core.table import NEW
from ui.block_menu import block_items, color_items, type_items
from ui.block_row import EDGE, BlockRow
from ui.dialogs import show_error
from ui.emoji_picker import pick_emoji
from ui.format_bar import FormatBar
from ui.menu import show_menu
from ui.page_head import PageHead
from ui.pictures import pick_image
from ui.properties import PropertyPanel
from ui.slash_menu import ITEMS, PAGE_ITEMS, SlashMenu, find_items
from ui.text_box import GTK, TextBox, is_altgr
from ui.theme import BODY_FONT, HANDLES_WIDTH, PAGE_FONTS, PAGE_TOP, PAGE_WIDTH, SMALL, THEME, TITLE_SIZE, color_scrollbar, face, px
from ui.widgets import FlatButton

WIDE_SIDE = px(96)    # "Tam genişlik" açıkken iki yandaki boşluk
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)
STEPS = {wx.WXK_UP: -1, wx.WXK_DOWN: 1}
TYPE_KEYS = dict(zip("012345678", ("text", "h1", "h2", "h3", "todo", "bullet", "number", "toggle", "code")))

STYLE_KEYS = {"B": BOLD, "I": ITALIC, "U": UNDERLINE, "E": CODE}    # Ctrl ile; üstü çizili Ctrl+Shift+S


class Editor(ScrolledPanel):
    def __init__(self, parent, on_change, pages=None, readonly=False):
        """pages: page_titles(), page_icons(), open_page(id), create_page(title) -> id, set_title(title),
        property_row(), backlinks() -> [(id, ad)] ve sayfanın görünüşü (look, set_look, images). Yoksa sayfa bağlantısı ve simge olmaz.
        readonly: yalnızca gösterir (sürüm geçmişinin önizlemesi)."""
        super().__init__(parent, style=wx.WANTS_CHARS)
        self.on_change = on_change
        self.pages = pages
        self.readonly = readonly
        self.document = Document()
        self.theme = THEME
        self.room = 0              # sayfanın yayılabileceği genişlik
        self.rows = []             # her blok için bir satır, aynı sırada
        self.selected = None       # seçili blokların (ilk, son) sırası
        self.anchor = 0            # seçimin başladığı blok
        self.copied = ("", [])     # panoya son koyduğumuz yazı ve asıl blokları
        self.menu = SlashMenu(self, self.pick_from_menu)
        self.bar = FormatBar(self, self.bar_types, self.bar_style, self.bar_colors)
        self.menu_place = None     # "/baş" yazısının (blok, başlangıç, bitiş) yeri
        self.menu_prefix = "/"     # menüyü açan işaret: "/" ya da "[["
        self.next_style = None     # sıradaki harfin (blok, imleç, biçim) bilgisi
        self.dragged = None        # sürüklenen (ilk, son) sıra
        self.drag_y = 0
        self.drop_line = wx.Panel(self, size=(-1, 3))
        self.drop_line.Hide()
        self.title = TextBox(self)    # sayfanın adı
        self.title.Bind(wx.EVT_TEXT, self.on_title)
        self.shown_title = ""
        self.title.Bind(wx.EVT_KEY_DOWN, self.on_title_key)
        self.title.Bind(wx.EVT_SET_FOCUS, self.on_title_focus)
        self.look = Look()
        self.head = PageHead(self, pages, self.title) if pages and not readonly else None    # kapak ve simge
        self.links = FlatButton(self, icon="link")    # bu sayfaya bağlantı verenler
        self.links.Bind(wx.EVT_BUTTON, lambda event: self.open_backlinks())
        self.links.Hide()
        self.properties = PropertyPanel(self, pages) if pages and not readonly else None    # sayfa veritabanı satırıysa
        self.page = wx.BoxSizer(wx.VERTICAL)    # satırlar burada dizilir
        column = wx.BoxSizer(wx.VERTICAL)
        column.Add(self.title, 0, wx.EXPAND | wx.LEFT, HANDLES_WIDTH + EDGE)
        column.Add(self.links, 0, wx.LEFT, HANDLES_WIDTH + EDGE - px(6))
        if self.properties:
            column.Add(self.properties, 0, wx.EXPAND | wx.LEFT, HANDLES_WIDTH + EDGE)
        column.AddSpacer(px(12))
        column.Add(self.page, 0, wx.EXPAND)
        center = wx.BoxSizer(wx.HORIZONTAL)    # yanlardaki boşluklar sayfayı ortalar
        self.left_space = center.Add((0, 0))
        center.Add(column, 1)
        self.right_space = center.Add((0, 0))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.head, 0, wx.EXPAND) if self.head else sizer.AddSpacer(PAGE_TOP)
        sizer.Add(center, 0, wx.EXPAND)
        sizer.AddSpacer(PAGE_TOP)
        self.SetSizer(sizer)
        self.SetupScrolling(scroll_x=False)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_SCROLLWIN, lambda event: (event.Skip(), self.bar.Hide()))
        if not readonly:
            self.Bind(wx.EVT_KEY_DOWN, self.on_select_key)
            self.Bind(wx.EVT_LEFT_DOWN, self.on_empty_click)
            self.Bind(wx.EVT_MOTION, self.on_drag)
            self.Bind(wx.EVT_LEFT_UP, self.on_drop)
            self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())
        self.set_theme(THEME)

    # --- Dışarıdan çağrılanlar ---

    def show(self, document, title=None):
        """title verilmezse sayfa adı kutusu görünmez."""
        self.menu.Hide()
        self.end_drag()
        self.selected = self.next_style = None
        self.document = document
        self.title.Show(title is not None)
        self.shown_title = title or ""
        self.title.ChangeValue(self.shown_title)
        self.apply_look(self.pages.look if self.pages else Look())
        self.title.show_hint(False)
        links = self.pages.backlinks() if self.pages and not self.readonly else []
        self.links.set_label(f"{len(links)} geri bağlantı")
        self.links.Show(bool(links))
        if self.properties:
            self.properties.show()
        self.sync()
        self.Scroll(0, 0)

    def commit(self):
        """Yarım yazılmış özellik değerini saklar."""
        if self.properties:
            self.properties.commit()

    def set_look(self, look):
        """Sayfanın simgesi, kapağı, yazı tipi, yazı boyu ve genişliği."""
        self.apply_look(look)
        self.show_blocks(range(len(self.rows)))
        self.fit_all()

    def apply_look(self, look):
        self.look = look
        if self.head:
            self.head.show(look)
        font = wx.FontInfo(TITLE_SIZE * (SMALL if look.small else 1)).FaceName(face(PAGE_FONTS.get(look.font, BODY_FONT)))
        self.title.SetFont(wx.Font(font.Bold()))
        self.title.paint("", self.theme)
        self.title.set_hint("Adsız", True, self.theme["faint"])
        self.place_sides()
        self.Layout()
        self.title.fit_height()

    def undo(self):
        self.go_back(self.document.undo)

    def redo(self):
        self.go_back(self.document.redo)

    def restore(self, blocks):
        """Sürüm geçmişinden seçilen eski hâle döner; Ctrl+Z ile vazgeçilebilir."""
        self.menu.Hide()
        self.end_drag()
        self.document.replace_all(blocks)
        self.apply((0, 0))

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(theme["back"])
        self.drop_line.SetBackgroundColour(theme["accent"])
        self.title.SetBackgroundColour(theme["back"])
        self.title.SetForegroundColour(theme["text"])
        self.title.paint("", theme)
        self.title.set_hint("Adsız", True, theme["faint"])
        if self.head:
            self.head.set_theme(theme)
            self.properties.set_theme(theme)
        self.menu.set_theme(theme)
        self.bar.theme = theme
        self.links.set_theme(theme)
        color_scrollbar(self, theme)
        self.show_blocks(range(len(self.rows)))
        self.Refresh()

    # --- Ekranı Document ile eşitleme ---

    def sync(self):
        """Yalnızca değişen satırları yeniler ve ilk değişen satırın sırasını döndürür."""
        if self.pages:
            self.document.set_titles(self.pages.page_titles())
        new = self.document.blocks
        old = [row.shown for row in self.rows]
        shorter = min(len(old), len(new))
        start = 0                                    # baştan kaç satır aynı
        while start < shorter and old[start] == new[start]:
            start += 1
        end = 0                                      # sondan kaç satır aynı
        while end < shorter - start and old[-1 - end] == new[-1 - end]:
            end += 1

        if not GTK:    # a frozen GTK text box cannot be measured
            self.Freeze()
        while len(self.rows) < len(new):
            self.add_row(len(self.rows) - end)
        while len(self.rows) > len(new):
            self.remove_row(len(self.rows) - end - 1)
        changed = set(range(start, len(new) - end))
        self.show_blocks(range(len(new)))            # seçim rengi değişmeyen satırlarda da kalkabilir
        visible = self.document.visible()
        icons = self.pages.page_icons() if self.pages else {}
        for i, row in enumerate(self.rows):
            row.set_marker(new[i], self.document.number(i) if new[i].type == "number" else 0,
                           icons.get(new[i].page, ""))
            if row.IsShown() != visible[i]:
                row.Show(visible[i])
                changed.add(i)
        self.Layout()                                # önce genişlikler belli olur
        for i in changed:
            self.rows[i].Layout()
            self.rows[i].fit_height()                # satır sayısı genişliğe bağlı
        self.place_rows()
        if self.IsFrozen():
            self.Thaw()
        if GTK and changed:    # new text boxes know their width only after this event
            wx.CallAfter(self.fit_all)
        return min(start, len(new) - 1)

    def show_blocks(self, numbers):
        first, end = 0, 0
        if self.selected:
            first, last = self.selected
            end = self.document.range_end(first, last)
        for i in numbers:
            self.rows[i].show(self.document.blocks[i], self.theme, first <= i < end, self.look)

    def add_row(self, i):
        row = BlockRow(self)
        self.rows.insert(i, row)
        self.page.Insert(i, row, 0, wx.EXPAND)
        if self.readonly:
            return
        row.box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        row.box.Bind(wx.EVT_TEXT, self.on_text)
        row.box.Bind(wx.EVT_TEXT_PASTE, lambda event: self.paste_into_text(self.rows.index(row)))
        row.box.Bind(wx.EVT_TEXT_URL, self.on_link)
        row.box.Bind(wx.EVT_LEFT_DOWN, self.on_box_click)
        row.box.Bind(wx.EVT_SET_FOCUS, self.on_focus)
        row.box.Bind(wx.EVT_KILL_FOCUS, self.on_focus_lost)
        for kind in (wx.EVT_LEFT_UP, wx.EVT_KEY_UP):    # seçim bunlardan sonra bellidir
            row.box.Bind(kind, lambda event: (event.Skip(), wx.CallAfter(self.update_bar, row)))
        row.marker.Bind(wx.EVT_LEFT_DOWN, self.on_marker_click)

    def remove_row(self, i):
        row = self.rows.pop(i)
        self.page.Detach(row)
        row.Hide()
        wx.CallAfter(row.Destroy)    # satır şu an kendi tuş olayının içinde olabilir

    def place_rows(self):
        self.Layout()
        self.FitInside()             # kaydırma alanını toplam boya göre ayarlar

    def on_size(self, event):
        event.Skip()
        room = self.room
        self.place_sides()
        if self.room == room:    # yalnızca boy değişti ya da çubuk belirdi: satırları ölçmek gerekmez
            wx.CallAfter(lambda: self and self.Layout())
        else:
            wx.CallAfter(self.fit_all)

    def place_sides(self):
        """Sayfayı ortalar; tam genişlikte iki yanda sabit boşluk kalır.

        Kaydırma çubuğunun yeri çubuk yokken de boş durur: sonradan belirince satırların genişliği değişmez.
        """
        self.room = room = self.GetSize().width - wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X, self)
        side = (room - PAGE_WIDTH) // 2
        if self.look.wide:
            side = min(side, WIDE_SIDE, room // 10)    # never wider than the normal margin
        side = max(HANDLES_WIDTH, side)
        self.left_space.AssignSpacer(side - HANDLES_WIDTH, 0)    # tutamaklar yazının solundaki boşlukta durur
        self.right_space.AssignSpacer(side + self.GetClientSize().width - room, 0)
        if self.head:
            self.head.set_left(side + EDGE)

    def fit_all(self):
        if not self:                 # pencere bu arada kapanmış olabilir
            return
        self.Layout()
        self.title.fit_height()
        for row in self.rows:
            row.fit_height()
        self.place_rows()

    # --- Odak ve seçim ---

    def focus(self, i, cursor):
        """İmleci bloğa koyar. Yazılamayan bloklar bunun yerine seçilir."""
        if not self.rows[i].IsShown():
            i = self.document.neighbor(i, -1)
        if self.document.blocks[i].type in ATOMIC:
            self.select(i, i)
        else:
            self.clear_selection()
            box = self.rows[i].box
            box.SetFocus()
            box.set_cursor(cursor)
            self.scroll_to_cursor(box)

    def scroll_to_cursor(self, box):
        """İmleç görünen alanın dışındaysa sayfayı kaydırır."""
        y = self.ScreenToClient(box.ClientToScreen(box.PositionToCoords(box.GetInsertionPoint()))).y
        below = y + box.GetCharHeight() + px(12) - self.GetClientSize().height
        unit = self.GetScrollPixelsPerUnit()[1]
        if y < 0:
            self.Scroll(-1, self.GetViewStart()[1] + y // unit)
        elif below > 0:
            self.Scroll(-1, self.GetViewStart()[1] + below // unit + 1)

    def select(self, anchor, head):
        """anchor ile head arasındaki blokları seçer; tuşlar artık editöre gelir."""
        self.menu.Hide()
        self.anchor = anchor
        self.selected = (min(anchor, head), max(anchor, head))
        self.show_blocks(range(len(self.rows)))
        self.take_focus()
        self.ScrollChildIntoView(self.rows[head])

    def clear_selection(self):
        if self.selected:
            self.selected = None
            self.show_blocks(range(len(self.rows)))

    def on_focus(self, event):
        event.Skip()
        event.GetEventObject().show_hint(True)
        wx.CallAfter(self.update_bar, event.GetEventObject().GetParent())    # çubuğun menüsünden dönünce yine görünsün
        if self.selected:    # pencereye geri dönünce Windows odağı kutuya verir; seçim sürsün
            wx.CallAfter(self.keep_selection)

    def keep_selection(self):
        if self and self.selected and self.GetTopLevelParent().IsActive():    # etkin değilken sonsuz döngü olurdu
            self.take_focus()

    def take_focus(self):
        """Gives the keyboard to the editor itself instead of one of its text boxes."""
        self.SetCanFocus(True)    # GTK does not let a window that has text boxes in it take the focus
        self.SetFocusIgnoringChildren()

    def on_focus_lost(self, event):
        event.Skip()
        event.GetEventObject().show_hint(False)
        self.menu.Hide()
        self.bar.Hide()

    def on_box_click(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if event.ShiftDown() and self.extend_selection(i):
            return
        if self.document.blocks[i].type == "page":
            self.open_link(i)
        elif self.document.blocks[i].type in ATOMIC:
            self.select(i, i)
        else:
            self.clear_selection()
            event.Skip()

    def extend_selection(self, i):
        """Shift+tık: imlecin olduğu bloktan tıklanana kadar seçer. Aynı bloktaysa False."""
        focused = [n for n, row in enumerate(self.rows) if row.box.HasFocus()]
        start = self.anchor if self.selected else focused[0] if focused else i
        if start == i:
            return False
        self.select(start, i)
        return True

    # --- Değişiklikten sonra ---

    def apply(self, place):
        """Document değiştikten sonra ekranı yeniler ve imleci yerine koyar."""
        self.selected = None
        self.sync()
        self.focus(*place)
        self.on_change()

    def apply_to(self, first, last, cursor):
        """apply gibi; ama cursor None ise (tuş seçimdeyken basıldıysa) bloklar seçili kalır."""
        if cursor is not None:
            self.apply((first, cursor))
            return
        self.selected = None
        self.sync()
        self.select(first, last)
        self.on_change()

    def go_back(self, action):
        self.menu.Hide()
        self.next_style = None
        self.end_drag()
        if action():
            self.selected = None
            i = self.sync()
            self.focus(i, len(self.document.blocks[i].text))
            self.on_change()

    # --- Sayfa adı ---

    def on_title(self, event):
        text = self.title.GetValue()
        if text == self.shown_title:    # Windows renk ve yazı tipi değişince de bu olayı gönderir
            return
        if "\n" in text:    # yapıştırılan yazı birkaç satır olabilir
            text = " ".join(text.split())
            self.title.ChangeValue(text)
            self.title.SetInsertionPointEnd()
        self.title.show_hint(True)
        if self.title.fit_height():
            self.place_rows()
        self.shown_title = text
        if self.pages:
            self.pages.set_title(text)

    def on_title_key(self, event):
        if event.GetKeyCode() in ENTER + (wx.WXK_DOWN, wx.WXK_TAB):
            self.focus(0, 0)
        else:
            event.Skip()

    def on_title_focus(self, event):
        event.Skip()
        self.clear_selection()

    # --- Klavye ---

    def on_text(self, event):
        row = event.GetEventObject().GetParent()
        i = self.rows.index(row)
        block = self.document.blocks[i]
        text = row.box.GetValue()
        if text == block.text:
            return
        typed = len(text) == len(block.text) + 1
        cursor = row.box.get_selected_range()[0]
        self.document.set_text(i, text, cursor)
        if typed and self.next_style and self.next_style[:2] == (i, cursor - 1):
            self.document.set_letter_style(i, cursor - 1, self.next_style[2])
        self.next_style = None
        row.shown = replace(block)
        row.paint(block, self.theme)
        if row.box.fit_height():
            self.place_rows()
            self.scroll_to_cursor(row.box)

        place = self.document.shortcut(i, cursor) if typed else None
        mark = self.document.inline_mark(i, cursor) if typed and not place else None
        if place or mark:
            self.sync()
            self.focus(*(place or mark))
            if mark:
                self.next_style = (*mark, 0)    # işaretten sonra düz yazı sürer
        elif typed and text[cursor - 1:cursor] == "/" and text[:cursor - 1][-1:] in ("", " ") and block.type != "code":
            self.open_menu(i, "/", cursor, self.find_commands)
        elif typed and self.pages and text[:cursor].endswith("[[") and block.type != "code":
            self.open_menu(i, "[[", cursor, self.find_pages)
        elif self.menu.IsShown():
            start = self.menu_place[1]
            query = start + len(self.menu_prefix)    # aranan yazının başladığı yer
            if text[start:query] == self.menu_prefix and cursor >= query and text[query:query + 1] != " ":
                self.menu_place = (i, start, cursor)
                self.menu.filter(text[query:cursor])
            else:
                self.menu.Hide()
        self.on_change()

    def on_key(self, event):
        """Metin kutusundayken basılan tuşlar."""
        box = event.GetEventObject()
        i = self.rows.index(box.GetParent())
        key = event.GetKeyCode()
        if is_altgr(event):
            event.Skip()
            return
        if self.menu.IsShown() and self.menu_key(key):
            return
        start, end = box.get_selected_range()
        block = self.document.blocks[i]
        length = len(block.text)
        control, shift = event.GetModifiers() == wx.MOD_CONTROL, event.GetModifiers() == wx.MOD_SHIFT
        if key == wx.WXK_TAB and block.type == "code" and not event.HasAnyModifiers():
            box.WriteText("    ")
        elif self.block_key(event, i, i, start):
            pass
        elif key in ENTER and event.ShiftDown():
            box.WriteText("\n")    # Windows'un kendisi \n yerine \v koyar
        elif key in ENTER:
            self.apply(self.document.split(i, start, end))
        elif key == wx.WXK_BACK and start == end == 0:
            self.apply_if(self.document.merge_up(i))
        elif key == wx.WXK_DELETE and start == end == length:
            self.apply_if(self.document.merge_down(i))
        elif key == wx.WXK_ESCAPE:
            self.select(i, i)
        elif key in STEPS and not event.ControlDown() and self.on_edge_line(box, 0 if key == wx.WXK_UP else box.GetLastPosition()):
            self.leave_box(i, STEPS[key], event)
        elif control and key == ord("A"):    # önce bloğun yazısı, ikinci basışta bütün bloklar
            box.SelectAll() if (start, end) != (0, length) else self.select(0, len(self.rows) - 1)
        elif (control and key == ord("V")) or (shift and key == wx.WXK_INSERT):
            self.paste_into_text(i)
        elif (control and key in (ord("C"), ord("X"), wx.WXK_INSERT)) or (shift and key == wx.WXK_DELETE):
            if start != end:    # yazıyı kutu kopyalar, biçimini biz saklarız
                part = block.part(start, end)
                self.copied = (part.text, [Block(text=part.text, styles=part.styles)])
            event.Skip()
        elif self.style_of(event):
            self.change_style(i, start, end, self.style_of(event))
        elif event.ControlDown() and not event.AltDown() and ord("A") <= key <= ord("Z"):
            pass    # kutunun kendi kısayolları (Ctrl+R sağa yaslama gibi) kullanılmaz
        else:
            event.Skip()    # diğer tuşları metin kutusu kendisi işler

    def on_select_key(self, event):
        """Bloklar seçiliyken basılan tuşlar."""
        if not self.selected or is_altgr(event):
            event.Skip()
            return
        if self.dragged:    # sürüklerken bloklar değişirse taşınacak sıra yanlış olur
            if event.GetKeyCode() == wx.WXK_ESCAPE:
                self.end_drag()
            return
        first, last = self.selected
        key = event.GetKeyCode()
        head = last if first == self.anchor else first    # seçimin hareketli ucu
        control = event.GetModifiers() == wx.MOD_CONTROL
        if self.block_key(event, first, last, None):
            pass
        elif key in STEPS:
            target = self.document.neighbor(head, STEPS[key])
            if target is not None:
                self.select(self.anchor if event.ShiftDown() else target, target)
        elif key in ENTER and self.document.blocks[head].type == "page":
            self.open_link(head)
        elif key in ENTER and self.document.blocks[head].type == "table":
            self.rows[head].content.focus(0, 0)
        elif key in ENTER or key == wx.WXK_ESCAPE:
            self.focus(head, len(self.document.blocks[head].text))
        elif key in (wx.WXK_BACK, wx.WXK_DELETE):
            self.apply(self.document.delete(first, last))
        elif self.style_of(event):
            self.document.set_style(first, self.document.range_end(first, last) - 1, self.style_of(event))
            self.apply_to(first, last, None)
        elif control and key == ord("A"):
            self.select(0, len(self.rows) - 1)
        elif control and key in (ord("C"), ord("X")):
            self.copy(first, last)
            if key == ord("X"):
                self.apply(self.document.delete(first, last))
        elif control and key == ord("V"):
            text = read_clipboard()
            if not text:
                self.paste_picture(last)
            else:
                self.apply(self.document.insert_after(last, self.to_blocks(text)))
        else:
            event.Skip()

    def block_key(self, event, first, last, cursor):
        """Yazarken de seçiliyken de çalışan blok komutları. Tuş bir komutsa True döndürür."""
        key = event.GetKeyCode()
        control, shift, alt = event.ControlDown(), event.ShiftDown(), event.AltDown()
        if control and key == ord("Z"):
            self.redo() if shift else self.undo()
        elif control and key == ord("Y"):
            self.redo()
        elif control and shift and 0 < key < 128 and chr(key) in TYPE_KEYS:
            self.document.set_type(first, TYPE_KEYS[chr(key)], last)
            self.apply_to(first, last, cursor)
        elif control and not shift and key == ord("D"):
            first, last = self.document.duplicate(first, last)
            self.apply_to(first, last, cursor)
        elif key in STEPS and (alt or (control and shift)):
            new = self.document.move_step(first, last, STEPS[key])
            self.apply_to(new, new + last - first, cursor)
        elif key == wx.WXK_TAB and not control:
            if self.document.shift(first, last, -1 if shift else 1):
                self.apply_to(first, last, cursor)
        elif control and key in ENTER:
            if self.document.blocks[first].type in ("todo", "toggle"):
                self.document.toggle(first)
                self.apply_to(first, last, cursor)
            else:
                self.apply(self.document.insert_after(last))
        else:
            return False
        return True

    def style_of(self, event):
        """Tuş bir biçim kısayoluysa biçimi, değilse None."""
        key = event.GetKeyCode()
        if event.GetModifiers() == wx.MOD_CONTROL and key < 128:
            return STYLE_KEYS.get(chr(key))
        if event.GetModifiers() == wx.MOD_CONTROL | wx.MOD_SHIFT and key == ord("S"):
            return STRIKE
        return None

    def change_style(self, i, start, end, style):
        block = self.document.blocks[i]
        if block.type == "code":
            return
        if start == end:    # seçim yoksa bundan sonra yazılacak harfe uygulanır
            if self.next_style and self.next_style[:2] == (i, start):
                value = self.next_style[2]
            else:
                value = DIGITS.index(fill(block.text, block.styles)[start - 1]) if start else 0
            self.next_style = (i, start, value ^ style)
            return
        self.document.set_style(i, i, style, start, end)
        self.sync()    # imleç ve seçim yerinde kalır
        self.on_change()

    def apply_if(self, place):
        if place:
            self.apply(place)

    def on_edge_line(self, box, edge):
        """İmleç, edge konumuyla aynı görünen satırda mı? (uzun yazı birkaç satıra taşabilir)"""
        return box.PositionToCoords(box.GetInsertionPoint()).y == box.PositionToCoords(edge).y

    def leave_box(self, i, step, event):
        """Kutunun ilk/son satırında ok tuşu: komşu bloğa geçer, Shift ile blokları seçer."""
        target = self.document.neighbor(i, step)
        if event.ShiftDown():
            self.select(i, i if target is None else target)
            return
        while target is not None and self.document.blocks[target].type in ATOMIC:
            target = self.document.neighbor(target, step)
        if target is None:
            if step == -1 and self.title.IsShown():
                self.title.SetFocus()
            else:
                event.Skip()
            return
        box, target_box = self.rows[i].box, self.rows[target].box
        edge = target_box.GetLastPosition() if step == -1 else 0
        x = box.PositionToCoords(box.GetInsertionPoint()).x    # imlecin yatay yeri korunur
        _, position = target_box.HitTestPos(wx.Point(x, target_box.PositionToCoords(edge).y))
        target_box.SetFocus()
        target_box.SetInsertionPoint(position)

    # --- Pano ---

    def copy(self, first, last):
        blocks = self.document.blocks[first:self.document.range_end(first, last)]
        level = min(block.indent for block in blocks)
        blocks = [replace(block, indent=block.indent - level) for block in blocks]
        text = blocks_to_markdown(blocks)
        self.copied = (text, blocks)
        write_clipboard(text)

    def to_blocks(self, text):
        """Panodaki yazı bizim kopyamızsa asıl bloklar kullanılır (renk ve açılır liste kaybolmaz)."""
        copied_text, blocks = self.copied
        return blocks if blocks and text == copied_text else from_markdown(text)

    def paste_into_text(self, i):
        text = read_clipboard()
        if not text:
            self.paste_picture(i)
            return
        box = self.rows[i].box
        ours = self.copied[1] and text == self.copied[0]
        if self.document.blocks[i].type == "code" or ("\n" not in text and not ours):
            box.WriteText(text)
            return
        start, end = box.get_selected_range()
        self.apply(self.document.insert_blocks(i, start, self.to_blocks(text), end))

    def paste_picture(self, i):
        """Panoda ekran görüntüsü gibi bir görsel varsa blok olarak ekler."""
        data = read_clipboard_picture() if self.pages else None
        if not data:
            return
        try:
            name = self.pages.images.add(data)
        except ValueError as error:    # çok büyük
            show_error(self, f"Görsel eklenemedi: {error}")
            return
        self.apply(self.document.insert_atomic(i, Block("image", image=name)))

    # --- Görsel ve tablo bloğu ---

    def resize_picture(self, row, percent):
        self.document.set_size(self.rows.index(row), percent)
        self.sync()
        self.on_change()

    def type_in_table(self, row, text):
        """Hücreye yazıldıkça çağrılır; arka arkaya yazılanlar tek geri alma adımıdır."""
        i = self.rows.index(row)
        self.document.set_text(i, text)
        row.box.ChangeValue(text)
        row.shown = replace(self.document.blocks[i])
        row.content.block = row.shown
        self.on_change()

    def edit_table(self, row, text, header):
        """Satır ya da sütun ekleme, silme."""
        self.document.set_table(self.rows.index(row), text, header)
        self.sync()
        self.on_change()

    def paste_plain(self, box):
        box.WriteText(" ".join(read_clipboard().split()))

    def select_row(self, row):
        self.select(self.rows.index(row), self.rows.index(row))

    def leave_block(self, row, step):
        """Tablonun üstünden ya da altından çıkınca komşu bloğa geçer."""
        i = self.document.neighbor(self.rows.index(row), step)
        if i is not None:
            self.focus(i, 0 if step == 1 else len(self.document.blocks[i].text))
        elif step == 1:
            self.apply(self.document.insert_after(self.rows.index(row)))

    # --- "/" ve "[[" menüsü ---

    def open_menu(self, i, prefix, cursor, find):
        self.menu_prefix = prefix
        self.menu_place = (i, cursor - len(prefix), cursor)
        self.menu.open_below(self.rows[i].box, find)

    def find_commands(self, query):
        return find_items(query, ITEMS + PAGE_ITEMS if self.pages else ITEMS)

    def find_pages(self, query):
        found = [(title or "Adsız", "page", str(id)) for id, title in self.pages.page_titles().items()
                 if fold(query) in fold(title or "Adsız")]
        return found + [("Yeni sayfa: " + (query or "Adsız"), "new_page", query)]

    def find_headings(self, query):
        return [("    " * (int(block.type[1]) - 1) + block.text, "goto", str(i))
                for i, block in self.document.headings() if fold(query) in fold(block.text)]

    def open_link(self, i):
        if self.pages:    # sayfa değişince bu satır silinir; önce fare olayı bitsin
            wx.CallAfter(self.pages.open_page, self.document.blocks[i].page)

    def open_backlinks(self):
        show_menu(self, [(title.strip() or "Adsız", lambda id=id: self.pages.open_page(id), "page")
                         for id, title in self.pages.backlinks()], self.links.ClientToScreen((0, px(32))))

    def menu_key(self, key):
        """Tuş menüye aitse işler ve True döndürür."""
        if key in STEPS:
            self.menu.step(STEPS[key])
        elif key in ENTER or key == wx.WXK_TAB:
            self.menu.pick()
        elif key == wx.WXK_ESCAPE:
            self.menu.Hide()
        else:
            return False
        return True

    def pick_from_menu(self, kind, value):
        i, slash, end = self.menu_place
        text = self.document.blocks[i].text
        self.document.set_text(i, text[:slash] + text[end:], slash)    # "/başlık" yazısı silinir
        if kind == "new_page":
            kind, value = "page", str(self.pages.create_page(value))
        if value == "image":
            picked = pick_image(self, self.pages.images) if self.pages else None
            if picked is None:
                self.apply((i, slash))
                return
        if kind in ("page", "insert") or value == "divider":
            new = (Block("page", "Adsız", page=int(value)) if kind == "page" else Block("divider") if value == "divider"
                   else Block("table", NEW) if value == "table" else Block("image", image=picked))
            place = self.document.insert_atomic(i, new)
            self.apply(place)
            if value == "table":
                self.rows[place[0] - 1].content.focus(0, 0)
            return
        if kind == "goto":
            self.document.reveal(int(value))
            self.apply((int(value), 0))
            return
        if kind in ("link", "outline"):    # bu komutlar ikinci bir menü açar
            self.apply((i, slash))
            if kind == "outline":
                self.open_menu(i, "", slash, self.find_headings)
            else:
                self.rows[i].box.WriteText("[")
                self.rows[i].box.WriteText("[")
            return
        if kind == "color":
            self.document.set_color(i, i, value)
        else:
            self.document.set_type(i, value)
        self.apply((i, slash))

    # --- Biçim çubuğu ---

    def update_bar(self, row):
        """Kutuda seçili yazı varsa çubuğu üstünde gösterir."""
        if not self or row not in self.rows:    # satır bu arada silinmiş olabilir
            return
        block = self.document.blocks[self.rows.index(row)]
        start, end = row.box.get_selected_range()
        if start == end or not row.box.HasFocus() or block.type in ("code", *ATOMIC):
            self.bar.Hide()
        else:
            self.bar.show_above(row, block, start, end)

    def bar_place(self):
        """Çubuğun gösterdiği seçimin (blok sırası, başlangıç, bitiş) yeri."""
        return self.rows.index(self.bar.row), self.bar.start, self.bar.end

    def bar_style(self, style):
        i, start, end = self.bar_place()
        self.change_style(i, start, end, style)
        self.update_bar(self.rows[i])

    def bar_types(self, point):
        i, start, end = self.bar_place()

        def set_type(type):
            self.document.set_type(i, type)
            self.apply((i, end))

        show_menu(self, type_items(self.document.blocks[i].type, set_type), point)

    def bar_colors(self, point):
        i, start, end = self.bar_place()

        def set_color(color):
            self.document.set_text_color(i, start, end, color)
            self.sync()
            self.on_change()

        show_menu(self, color_items(letter_color(self.document.blocks[i].styles, start), set_color), point)

    # --- Fare ---

    def on_plus(self, event):
        """Alta boş blok açıp "/" menüsünü gösterir; blok zaten boşsa onu kullanır."""
        i = self.rows.index(event.GetEventObject().GetParent())
        block = self.document.blocks[i]
        place = (i, 0) if block.type == "text" and not block.text else self.document.insert_after(i)
        self.apply(place)
        self.rows[place[0]].box.WriteText("/")

    def on_marker_click(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if self.document.blocks[i].type in ("todo", "toggle"):
            self.document.toggle(i)
            self.apply((i, len(self.document.blocks[i].text)))
        elif self.document.blocks[i].type == "callout":
            block, marker = self.document.blocks[i], event.GetEventObject()

            def change(icon):
                if self.document.blocks[i:i + 1] == [block]:    # pencere açıkken silinmiş olabilir
                    self.document.set_icon(i, icon)
                    self.apply((i, len(block.text)))

            pick_emoji(self, change, marker.ClientToScreen((0, marker.GetSize().height)))

    def on_link(self, event):
        if event.GetMouseEvent().LeftUp():
            link = event.GetEventObject().GetRange(event.GetURLStart(), event.GetURLEnd())
            if link.startswith("www."):
                link = "https://" + link
            if link.startswith(("http://", "https://")):    # file: gibi bağlantılar program çalıştırabilir
                wx.LaunchDefaultBrowser(link)

    def on_empty_click(self, event):
        """Blokların altındaki boşluğa tıklayınca son bloğa geçer; yanlardaki boşluk bir şey yapmaz."""
        if self.rows and event.GetPosition().y > self.page_bottom():
            i = len(self.rows) - 1
            self.focus(i, len(self.document.blocks[i].text))

    def on_drag_start(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if event.ShiftDown() and self.extend_selection(i):
            return
        if not self.selected or not self.selected[0] <= i <= self.selected[1]:
            self.select(i, i)
        self.dragged = self.selected
        self.drag_y = self.ScreenToClient(event.GetEventObject().ClientToScreen(event.GetPosition())).y
        self.CaptureMouse()    # fare editörün dışına çıksa da olaylar gelmeye devam eder

    def on_drag(self, event):
        if not self.dragged:
            return
        y = event.GetPosition().y
        if not self.drop_line.IsShown() and abs(y - self.drag_y) < 4:    # tıklarken el titremesi sürükleme sayılmaz
            return
        if y < px(20) or y > self.GetClientSize().height - px(20):    # kenarda sayfa kayar
            self.Scroll(-1, self.GetViewStart()[1] + (-1 if y < px(20) else 1))
        gap = self.gap_at(y)
        if gap < len(self.rows):
            line_y = self.rows[gap].GetPosition().y - 2
        else:
            line_y = self.page_bottom()
        self.drop_line.SetSize(self.rows[0].GetPosition().x + HANDLES_WIDTH, line_y,
                               self.rows[0].GetSize().width - HANDLES_WIDTH, 3)
        self.drop_line.Show()
        self.drop_line.Raise()

    def page_bottom(self):
        return max(row.GetRect().GetBottom() for row in self.rows if row.IsShown())

    def gap_at(self, y):
        """Bırakılan bloğun önüne geleceği satırın sırası."""
        for i, row in enumerate(self.rows):
            if row.IsShown() and row.GetPosition().y + row.GetSize().height / 2 > y:
                return i
        return len(self.rows)

    def on_drop(self, event):
        if not self.dragged:
            return
        first, last = self.dragged
        gap = self.gap_at(event.GetPosition().y)
        clicked = not self.drop_line.IsShown()
        self.end_drag()
        if clicked:
            show_menu(self, self.block_menu(first, last), search=True)
            return
        new = self.document.move_to(first, last, gap)
        if new != first:
            self.apply_to(new, new + last - first, None)

    def end_drag(self):
        self.dragged = None
        self.drop_line.Hide()
        if self.HasCapture():
            self.ReleaseMouse()

    def block_menu(self, first, last):
        def set_type(type):
            self.document.set_type(first, type, last)
            self.apply_to(first, last, None)

        def set_color(color):
            self.document.set_color(first, self.document.range_end(first, last) - 1, color)
            self.apply_to(first, last, None)

        block = self.document.blocks[first]
        return block_items(block.type, block.color, self.document.count(first, last), set_type, set_color,
                           lambda: self.apply_to(*self.document.duplicate(first, last), None),
                           lambda: self.apply(self.document.delete(first, last)))


def read_clipboard():
    data = wx.TextDataObject()
    if wx.TheClipboard.Open():
        wx.TheClipboard.GetData(data)
        wx.TheClipboard.Close()
    return data.GetText().replace("\r\n", "\n")


def read_clipboard_picture():
    """Panodaki görselin PNG içeriği; yoksa None."""
    data = wx.BitmapDataObject()
    if not wx.TheClipboard.Open():
        return None
    found = wx.TheClipboard.IsSupported(wx.DataFormat(wx.DF_BITMAP)) and wx.TheClipboard.GetData(data)
    wx.TheClipboard.Close()
    stream = io.BytesIO()
    return stream.getvalue() if found and data.GetBitmap().ConvertToImage().SaveFile(stream, wx.BITMAP_TYPE_PNG) else None


def write_clipboard(text):
    if wx.TheClipboard.Open():
        wx.TheClipboard.SetData(wx.TextDataObject(text))
        wx.TheClipboard.Close()


def sample_blocks():
    return [
        Block("h1", "Python projesi"),
        Block("text", "Bu sayfa editörü tek başına denemek için. Boş bir satırda / yazın."),
        Block("callout", "Esc bloğu seçer, Tab içeri alır."),
        Block("text", "Kalın, italik, kod. https://python.org", styles="11111" + "00" + "222222" + "00" + "ggg" + "0" * 20),
        Block("h2", "Yapılacaklar"),
        Block("todo", "Kapsamı belirle", True),
        Block("todo", "Editörü bitir"),
        Block("todo", "Testleri yaz", indent=1),
        Block("toggle", "Açılır liste"),
        Block("bullet", "Birinci madde", indent=1),
        Block("bullet", "İkinci madde", indent=1),
        Block("number", "Önce bu"),
        Block("number", "Sonra bu", color="red"),
        Block("divider"),
        Block("quote", "Az kod, az hata.", color="blue_back"),
        Block("code", "def topla(a, b):\n    return a + b"),
        Block(),
    ]


if __name__ == "__main__":
    # py -m ui.editor       örnek sayfa
    # py -m ui.editor 200   200 bloklu sayfa
    blocks = [Block("text", f"Blok {n + 1}") for n in range(int(sys.argv[1]))] if len(sys.argv) > 1 else sample_blocks()
    app = wx.App()
    frame = wx.Frame(None, title="Editör", size=(800, 800))
    editor = Editor(frame, on_change=lambda: None)
    editor.show(Document(blocks))
    editor.focus(len(blocks) - 1, 0)
    frame.Show()
    app.MainLoop()
