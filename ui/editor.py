"""Bir sayfanın bloklarını gösterir; klavyeyi, odağı ve sürüklemeyi yönetir."""
import sys

import wx
from wx.lib.scrolledpanel import ScrolledPanel

from core.document import SHORTCUTS, Block, Document
from ui.block_row import BlockRow
from ui.slash_menu import SlashMenu
from ui.theme import LIGHT


class Editor(ScrolledPanel):
    def __init__(self, parent, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.document = Document()
        self.theme = LIGHT
        self.rows = []
        self.menu = SlashMenu(self, self.pick_type)
        self.menu_row = None      # menünün açıldığı satır
        self.dragged = None       # sürüklenen satır
        self.drop_line = wx.Panel(self, size=(-1, 3))
        self.drop_line.Hide()
        self.SetSizer(wx.BoxSizer(wx.VERTICAL))
        self.SetupScrolling(scroll_x=False)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_empty_click)
        self.Bind(wx.EVT_MOTION, self.on_drag)
        self.Bind(wx.EVT_LEFT_UP, self.on_drop)
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())
        self.set_theme(LIGHT)

    # --- Dışarıdan çağrılanlar ---

    def show(self, document):
        self.menu.Hide()
        self.document = document
        self.sync()
        self.Scroll(0, 0)

    def undo(self):
        self.go_back(self.document.undo)

    def redo(self):
        self.go_back(self.document.redo)

    def set_theme(self, theme):
        self.theme = theme
        self.SetBackgroundColour(theme["back"])
        self.drop_line.SetBackgroundColour(theme["accent"])
        for row, block in zip(self.rows, self.document.blocks):
            row.show(block, theme)
        self.Refresh()

    # --- Ekranı Document ile eşitleme ---

    def sync(self):
        """Yalnızca değişen satırları yeniler ve ilk değişen satırın sırasını döndürür."""
        blocks = self.document.blocks
        old = [row.shown for row in self.rows]
        new = [(block.type, block.text, block.checked) for block in blocks]
        shorter = min(len(old), len(new))
        start = 0                                    # baştan kaç satır aynı
        while start < shorter and old[start] == new[start]:
            start += 1
        end = 0                                      # sondan kaç satır aynı
        while end < shorter - start and old[-1 - end] == new[-1 - end]:
            end += 1

        self.Freeze()
        while len(self.rows) < len(new):
            self.add_row(len(self.rows) - end)
        while len(self.rows) > len(new):
            self.remove_row(len(self.rows) - end - 1)
        for i in range(start, len(new) - end):
            self.rows[i].show(blocks[i], self.theme)
        for i, row in enumerate(self.rows):
            row.set_marker(blocks[i].type, blocks[i].checked, self.document.number(i))
        self.Layout()                                # önce genişlikler belli olur
        for row in self.rows[start:len(new) - end]:
            row.box.fit_height()                     # satır sayısı genişliğe bağlı
        self.place_rows()
        self.Thaw()
        return min(start, len(new) - 1)

    def add_row(self, i):
        row = BlockRow(self)
        row.box.Bind(wx.EVT_KEY_DOWN, self.on_key)
        row.box.Bind(wx.EVT_TEXT, self.on_text)
        row.box.Bind(wx.EVT_KILL_FOCUS, self.on_focus_lost)
        row.handle.Bind(wx.EVT_LEFT_DOWN, self.on_drag_start)
        row.marker.Bind(wx.EVT_LEFT_DOWN, self.on_marker_click)
        self.rows.insert(i, row)
        self.GetSizer().Insert(i, row, 0, wx.EXPAND | wx.TOP | wx.RIGHT, 4)

    def remove_row(self, i):
        row = self.rows.pop(i)
        self.GetSizer().Detach(row)
        row.Hide()
        wx.CallAfter(row.Destroy)    # satır şu an kendi tuş olayının içinde olabilir

    def place_rows(self):
        self.Layout()
        self.FitInside()             # kaydırma alanını toplam boya göre ayarlar

    def on_size(self, event):
        event.Skip()
        wx.CallAfter(self.fit_all)

    def fit_all(self):
        if not self:                 # pencere bu arada kapanmış olabilir
            return
        self.Layout()
        for row in self.rows:
            row.box.fit_height()
        self.place_rows()

    def focus(self, i, cursor):
        box = self.rows[i].box
        box.SetFocus()
        box.set_cursor(cursor)

    def apply(self, place):
        """Document değiştikten sonra ekranı yeniler ve imleci yerine koyar."""
        self.sync()
        self.focus(*place)
        self.on_change()

    def go_back(self, action):
        self.menu.Hide()
        if action():
            i = self.sync()
            self.focus(i, len(self.document.blocks[i].text))
            self.on_change()

    # --- Klavye ---

    def on_text(self, event):
        row = event.GetEventObject().GetParent()
        i = self.rows.index(row)
        block = self.document.blocks[i]
        text = row.box.GetValue()
        if text == block.text:
            return
        self.document.set_text(i, text)
        row.shown = (block.type, text, block.checked)
        if row.box.fit_height():
            self.place_rows()

        cursor = row.box.get_selected_range()[0]
        if text[:cursor] in SHORTCUTS and self.document.shortcut(i):    # kısayolun boşluğu yeni yazıldı
            self.sync()
            self.focus(i, 0)
        elif text == "/" and block.type != "code":
            self.menu_row = row
            self.menu.open_below(row.box)
        elif self.menu.IsShown():
            if text.startswith("/"):
                self.menu.filter(text[1:])
            else:
                self.menu.Hide()
        self.on_change()

    def on_key(self, event):
        box = event.GetEventObject()
        i = self.rows.index(box.GetParent())
        key = event.GetKeyCode()
        if self.menu.IsShown() and self.menu_key(key):
            return
        start, end = box.get_selected_range()
        text = self.document.blocks[i].text
        last = len(self.rows) - 1
        plain = not event.HasAnyModifiers()

        if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and event.ControlDown():
            self.apply(self.document.insert_after(i))
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not event.ShiftDown():
            self.document.set_text(i, text[:start] + text[end:])    # seçili yazı silinir
            self.apply(self.document.split(i, start))
        elif key == wx.WXK_BACK and start == end == 0:
            place = self.document.merge_up(i)
            if place:
                self.apply(place)
        elif key == wx.WXK_DELETE and start == end == len(text) and i < last:
            self.document.merge_up(i + 1)
            self.apply((i, len(text)))
        elif key in (wx.WXK_UP, wx.WXK_DOWN) and event.AltDown():
            self.apply((self.document.move(i, i - 1 if key == wx.WXK_UP else i + 1), start))
        elif key == wx.WXK_UP and plain and i > 0 and self.on_edge_line(box, 0):
            above = self.rows[i - 1].box
            self.go_to_line(box, above, above.GetLastPosition())
        elif key == wx.WXK_DOWN and plain and i < last and self.on_edge_line(box, box.GetLastPosition()):
            self.go_to_line(box, self.rows[i + 1].box, 0)
        elif event.ControlDown() and not event.AltDown() and key == ord("Z"):
            self.undo()
        elif event.ControlDown() and not event.AltDown() and key == ord("Y"):
            self.redo()
        else:
            event.Skip()    # diğer tuşları metin kutusu kendisi işler

    def on_edge_line(self, box, edge):
        """İmleç, edge konumuyla aynı görünen satırda mı? (uzun yazı birkaç satıra taşabilir)"""
        return box.PositionToCoords(box.GetInsertionPoint()).y == box.PositionToCoords(edge).y

    def go_to_line(self, box, target, edge):
        """target içinde edge'in satırına, imlecin yatay yerini koruyarak geçer."""
        x = box.PositionToCoords(box.GetInsertionPoint()).x
        y = target.PositionToCoords(edge).y
        _, position = target.HitTestPos(wx.Point(x, y))
        target.SetFocus()
        target.SetInsertionPoint(position)

    # --- "/" menüsü ---

    def menu_key(self, key):
        """Tuş menüye aitse işler ve True döndürür."""
        if key == wx.WXK_UP:
            self.menu.step(-1)
        elif key == wx.WXK_DOWN:
            self.menu.step(1)
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.menu.pick()
        elif key == wx.WXK_ESCAPE:
            self.menu.Hide()
        else:
            return False
        return True

    def pick_type(self, type):
        i = self.rows.index(self.menu_row)
        self.document.set_text(i, "")
        self.document.set_type(i, type)
        self.apply((i, 0))

    def on_focus_lost(self, event):
        event.Skip()
        if event.GetWindow() is not self.menu.list:    # menüye tıklanınca kapanmasın
            self.menu.Hide()

    # --- Fare ---

    def on_marker_click(self, event):
        i = self.rows.index(event.GetEventObject().GetParent())
        if self.document.blocks[i].type == "todo":
            self.document.toggle(i)
            self.apply((i, len(self.document.blocks[i].text)))

    def on_empty_click(self, event):
        """Blokların altındaki boşluğa tıklayınca son bloğa geçer."""
        if self.rows:
            self.focus(len(self.rows) - 1, len(self.document.blocks[-1].text))

    def on_drag_start(self, event):
        self.dragged = event.GetEventObject().GetParent()
        self.CaptureMouse()    # fare editörün dışına çıksa da olaylar gelmeye devam eder

    def on_drag(self, event):
        if not self.dragged:
            return
        y = event.GetPosition().y
        if y < 20 or y > self.GetClientSize().height - 20:    # kenarda sayfa kayar
            self.Scroll(-1, self.GetViewStart()[1] + (-1 if y < 20 else 1))
        gap = self.gap_at(y)
        if gap < len(self.rows):
            line_y = self.rows[gap].GetPosition().y - 3
        else:
            line_y = self.rows[-1].GetRect().GetBottom()
        self.drop_line.SetSize(30, line_y, self.GetClientSize().width - 40, 3)
        self.drop_line.Show()
        self.drop_line.Raise()

    def gap_at(self, y):
        """y yüksekliğinin üstünde kalan satır sayısı, yani bırakılacak aralık."""
        return sum(row.GetPosition().y + row.GetSize().height / 2 < y for row in self.rows)

    def on_drop(self, event):
        if not self.dragged:
            return
        i = self.rows.index(self.dragged)
        gap = self.gap_at(event.GetPosition().y)
        self.end_drag()
        new_i = gap - 1 if gap > i else gap    # satır yerinden çıkınca alttakiler bir yukarı kayar
        if new_i != i:
            self.apply((self.document.move(i, new_i), 0))

    def end_drag(self):
        self.dragged = None
        self.drop_line.Hide()
        if self.HasCapture():
            self.ReleaseMouse()


def sample_blocks():
    return [
        Block("h1", "Python projesi"),
        Block("text", "Bu sayfa editörü tek başına denemek için. Boş bir satırda / yazın."),
        Block("h2", "Yapılacaklar"),
        Block("todo", "Kapsamı belirle", True),
        Block("todo", "Editörü bitir"),
        Block("bullet", "Birinci madde"),
        Block("bullet", "İkinci madde"),
        Block("number", "Önce bu"),
        Block("number", "Sonra bu"),
        Block("quote", "Az kod, az hata."),
        Block("code", "def topla(a, b):\n    return a + b"),
        Block(),
    ]


if __name__ == "__main__":
    # py -m ui.editor       örnek sayfa
    # py -m ui.editor 200   200 bloklu sayfa
    blocks = [Block("text", f"Blok {n + 1}") for n in range(int(sys.argv[1]))] if len(sys.argv) > 1 else sample_blocks()
    app = wx.App()
    frame = wx.Frame(None, title="Editör", size=(800, 700))
    editor = Editor(frame, on_change=lambda: None)
    editor.show(Document(blocks))
    editor.focus(len(blocks) - 1, 0)
    frame.Show()
    app.MainLoop()
