"""Kenar çubuğundaki sayfa listesi: bölümler, iç içe sayfalar ve üstüne gelince çıkan düğmeler."""
from dataclasses import dataclass

import wx

from ui.theme import THEME as theme
from ui.theme import GAP, ROW_HEIGHT, color_scrollbar, px
from ui.widgets import draw_icon, draw_round, draw_text, ui_font

FAVORITES, PRIVATE = "Favoriler", "Özel"
INDENT = px(12)          # her iç sayfa bu kadar sağdan başlar
BUTTON = px(24)          # "⋯", "+" ve açma okunun genişliği
DRAG_START = 5       # fare bu kadar piksel oynayınca tıklama sürüklemeye döner
ENTER = (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER)


@dataclass
class Row:
    kind: str        # "section", "page" ya da açılmış ama iç sayfası olmayan sayfanın altındaki "empty"
    section: str
    id: int = None   # bölüm başlığında None
    title: str = ""
    depth: int = 0
    icon: str = "page"

    @property
    def key(self):
        return self.section, self.id


class PageList(wx.VListBox):
    def __init__(self, parent, actions):
        """actions: open_page, add_page, rename_page, delete_page, move_page ve page_menu işlevleri olan nesne."""
        super().__init__(parent, style=wx.BORDER_NONE | wx.WANTS_CHARS)
        self.actions = actions
        self.rows = []
        self.open = {(FAVORITES, None), (PRIVATE, None)}    # açık bölüm ve sayfaların anahtarları
        self.current = None        # sağda açık olan sayfa
        self.hovered = wx.NOT_FOUND
        self.pressed = None        # fareyle basılan (sıra, nokta)
        self.dragging = False
        self.drop = None           # bırakılacak yer: (sıra, önüne mi)
        self.title_box = None      # adı değiştirilen satırın yazı kutusu
        self.show_pages([], [], set(), {})
        self.SetBackgroundColour(theme["side"])
        color_scrollbar(self, theme)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        self.Bind(wx.EVT_LEFT_DCLICK, self.on_press)
        self.Bind(wx.EVT_LEFT_UP, self.on_release)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hovered(wx.NOT_FOUND))
        self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, lambda event: self.end_drag())
        self.Bind(wx.EVT_CONTEXT_MENU, self.on_context)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key)
        for kind in (wx.EVT_SET_FOCUS, wx.EVT_KILL_FOCUS):
            self.Bind(kind, self.on_focus)

    # --- Satırlar ---

    def show_pages(self, pages, favorites, databases, icons):
        """pages: Store.pages(); favorites: Store.favorites(); databases: veritabanı olan sayfaların id'leri;
        icons: {id: emoji}, simgesi olan sayfalar."""
        self.titles = {id: title for id, _, title, _ in pages}
        self.parents = {id: parent for id, parent, _, _ in pages}
        self.children = {}
        for id, parent, _, _ in pages:
            self.children.setdefault(parent, []).append(id)
        self.favorites = [id for id, _ in favorites]
        self.databases, self.icons = databases, icons
        self.build()

    def build(self):
        """Satırları baştan kurar; seçili satır yeni listede de varsa seçili kalır."""
        n = self.GetSelection()
        selected = self.rows[n].key if n != wx.NOT_FOUND else None
        self.rows = []
        for section, ids in ((FAVORITES, self.favorites), (PRIVATE, self.children.get(None, []))):
            if ids or section == PRIVATE:
                self.rows.append(Row("section", section, title=section))
                if (section, None) in self.open:
                    self.add_rows(section, ids, 0)
        self.SetItemCount(len(self.rows))
        self.SetSelection(self.find(selected))
        self.Refresh()

    def add_rows(self, section, ids, depth):
        for id in ids:
            self.rows.append(Row("page", section, id, self.titles[id], depth, self.icon(id)))
            if (section, id) in self.open and id not in self.databases:    # veritabanının satırları listede durmaz
                if id in self.children:
                    self.add_rows(section, self.children[id], depth + 1)
                else:
                    self.rows.append(Row("empty", section, id, "İç sayfa yok", depth + 1))

    def find(self, key):
        return next((n for n, row in enumerate(self.rows) if row.key == key), wx.NOT_FOUND)

    def icon(self, id):
        return self.icons.get(id) or ("database" if id in self.databases else "page")

    def path(self, id):
        """En üstten bu sayfaya kadar sayfaların id'leri."""
        found = []
        while id is not None:
            found.insert(0, id)
            id = self.parents.get(id)
        return found

    def show_current(self, id):
        """Açık sayfayı işaretler; kapalı dalların içindeyse üst sayfaları açar. Satırsa veritabanı işaretlenir."""
        id = next((parent for parent in self.path(id) if parent in self.databases), id)
        self.current = id
        self.open.update((PRIVATE, parent) for parent in self.path(id)[:-1])
        self.build()
        n = self.GetSelection()
        if n == wx.NOT_FOUND or self.rows[n].id != id:
            self.SetSelection(self.find((PRIVATE, id)))

    def set_title(self, id, title):
        """Ad editörde yazılırken satır da değişir."""
        self.titles[id] = title
        self.build()

    def toggle(self, row):
        self.open ^= {row.key}    # varsa çıkarır, yoksa ekler
        self.build()

    # --- Çizim ---

    def OnMeasureItem(self, n):
        return ROW_HEIGHT

    def OnDrawBackground(self, dc, rect, n):
        pass    # zemini OnDrawItem çizer

    def OnDrawItem(self, dc, rect, n):
        row = self.rows[n]
        box = wx.Rect(rect.x + GAP, rect.y, rect.width - 2 * GAP, rect.height - 1)
        hovered = n == self.hovered and not self.dragging
        lit = hovered or (self.IsSelected(n) and self.HasFocus())
        current = row.kind == "page" and row.id == self.current
        if self.drop == (n, False):
            draw_round(dc, box, px(6), theme["drop"])
        elif current or (lit and row.kind != "empty"):
            draw_round(dc, box, px(6), theme["side_select"])
        if self.drop == (n, True):
            draw_round(dc, wx.Rect(box.x, box.y, box.width, px(4)), 1, theme["accent"])

        x = self.arrow_x(row)
        right = box.x + box.width
        if hovered and row.kind != "empty":
            for name in self.buttons(row):
                right -= BUTTON
                draw_icon(dc, name, wx.Rect(right, box.y, BUTTON, box.height), theme["faint"])
        if row.kind == "page":
            name = row.icon if not lit or row.id in self.databases else "down" if row.key in self.open else "right"
            draw_icon(dc, name, wx.Rect(x, box.y, BUTTON, box.height), theme["faint"])
        if row.kind != "section":
            x += BUTTON + px(4)
        dc.SetFont(ui_font(9, 500) if row.kind == "section" else ui_font(weight=500))
        dc.SetTextForeground(theme["side_text_select" if current else "side_text" if row.kind == "page" else "faint"])
        draw_text(dc, row.title or "Adsız", wx.Rect(x, box.y, right - x - px(4), box.height))

    def arrow_x(self, row):
        return GAP + (px(8) if row.kind == "section" else px(4) + row.depth * INDENT)

    def buttons(self, row):
        """Satırın sağındaki düğmeler, sağdan sola."""
        if row.kind == "page":
            return ["add", "more"]
        return ["add"] if row.key == (PRIVATE, None) else []

    def part_at(self, n, x):
        """Satırın x noktasındaki parçası: "add", "more", "arrow" ya da ""."""
        row = self.rows[n]
        i = (self.GetClientSize().width - GAP - x) // BUTTON
        if 0 <= i < len(self.buttons(row)):
            return self.buttons(row)[i]
        if row.kind == "page" and row.id not in self.databases and 0 <= x - self.arrow_x(row) < BUTTON:
            return "arrow"
        return ""

    # --- Fare ---

    def set_hovered(self, n):
        if n != self.hovered:
            self.hovered = n
            self.Refresh()

    def on_focus(self, event):
        event.Skip()
        self.Refresh()

    def on_press(self, event):
        event.Skip()    # satırı VListBox seçer
        n = self.VirtualHitTest(event.GetPosition().y)
        self.pressed = (n, event.GetPosition()) if n != wx.NOT_FOUND else None

    def on_motion(self, event):
        point = event.GetPosition()
        self.set_hovered(self.VirtualHitTest(point.y))
        if not self.pressed or not event.LeftIsDown():
            return
        n, start = self.pressed
        moved = max(abs(point.x - start.x), abs(point.y - start.y))
        if not self.dragging and moved >= DRAG_START and self.rows[n].kind == "page" and self.rows[n].section == PRIVATE:
            self.dragging = True
            self.CaptureMouse()    # bırakma olayı pencerenin dışında da gelsin
        if self.dragging:
            if point.y < ROW_HEIGHT:
                self.ScrollRows(-1)
            elif point.y > self.GetClientSize().height - ROW_HEIGHT:
                self.ScrollRows(1)
            self.drop = self.drop_at(point)
            self.Refresh()

    def drop_at(self, point):
        """Satır "içine", satırın üst üçte biri "önüne" demektir; bırakılamayan yerde None."""
        n = self.VirtualHitTest(point.y)
        if not self.GetClientRect().Contains(point):
            return None
        if n == wx.NOT_FOUND:
            return n, False    # listenin altındaki boşluk: en üst düzeyde sona
        row = self.rows[n]
        if row.section != PRIVATE or self.rows[self.pressed[0]].id in self.path(row.id):
            return None        # sayfa kendisinin ya da kendi iç sayfasının altına giremez
        top = sum(self.OnGetRowHeight(i) for i in range(self.GetVisibleRowsBegin(), n))
        return n, row.kind == "page" and point.y - top < ROW_HEIGHT // 3

    def on_release(self, event):
        event.Skip()
        pressed, dragging, drop = self.pressed, self.dragging, self.drop
        self.end_drag()
        if dragging and drop:
            n, before = drop
            row = self.rows[n] if n != wx.NOT_FOUND else Row("section", PRIVATE)
            if before:
                self.actions.move_page(self.rows[pressed[0]].id, self.parents[row.id], row.id)
            else:
                self.open.add((PRIVATE, row.id))    # taşınan sayfa görünsün
                self.actions.move_page(self.rows[pressed[0]].id, row.id)
        elif pressed and not dragging and self.VirtualHitTest(event.GetPosition().y) == pressed[0]:
            self.click(pressed[0], self.part_at(pressed[0], event.GetPosition().x))

    def end_drag(self):
        self.pressed = self.drop = None
        self.dragging = False
        if self.HasCapture():
            self.ReleaseMouse()
        self.Refresh()

    def click(self, n, part=""):
        row = self.rows[n]
        if part == "add":
            self.open.add(row.key)
            self.actions.add_page(row.id)
        elif part == "more":
            self.actions.page_menu(row.id)
        elif part == "arrow" or row.kind == "section":
            self.toggle(row)
        elif row.kind == "page":
            self.actions.open_page(row.id)

    def on_context(self, event):
        point = event.GetPosition()
        if point != wx.DefaultPosition:    # klavyeden açılınca seçili satır kullanılır
            self.SetSelection(self.VirtualHitTest(self.ScreenToClient(point).y))
        n = self.GetSelection()
        if n != wx.NOT_FOUND and self.rows[n].kind == "page":
            self.actions.page_menu(self.rows[n].id)

    # --- Klavye; yukarı ve aşağı oku VListBox yönetir ---

    def on_key(self, event):
        key, n = event.GetKeyCode(), self.GetSelection()
        if key == wx.WXK_ESCAPE and self.dragging:
            self.end_drag()
            return
        if n == wx.NOT_FOUND or event.HasAnyModifiers() or self.rows[n].kind == "empty":
            event.Skip()
            return
        row = self.rows[n]
        if key in ENTER:
            self.click(n)
        elif key == wx.WXK_RIGHT and row.key not in self.open:
            self.toggle(row)
        elif key == wx.WXK_LEFT and row.key in self.open:
            self.toggle(row)
        elif key == wx.WXK_LEFT and row.depth:
            self.SetSelection(self.find((row.section, self.parents[row.id])))
        elif key == wx.WXK_F2 and row.id is not None:
            self.edit_title(row.id)
        elif key == wx.WXK_DELETE and row.id is not None:
            self.actions.delete_page(row.id, confirm=True)
        else:
            event.Skip()

    # --- Ad değiştirme ---

    def edit_title(self, id):
        """Satırın üstünde yazı kutusu açar: Enter ya da başka yere tıklamak kaydeder, Esc vazgeçer."""
        n = self.GetSelection()
        if n == wx.NOT_FOUND or self.rows[n].id != id:
            n = next((i for i, row in enumerate(self.rows) if row.id == id), None)
            if n is None:
                self.show_current(id)
                n = self.GetSelection()
            self.SetSelection(n)    # görünür değilse oraya kaydırır
        x = self.arrow_x(self.rows[n]) + BUTTON
        y = sum(self.OnGetRowHeight(i) for i in range(self.GetVisibleRowsBegin(), n))
        size = (self.GetClientSize().width - x - GAP, ROW_HEIGHT - 2)
        self.title_box = wx.TextCtrl(self, value=self.titles[id], pos=(x, y), size=size, style=wx.TE_PROCESS_ENTER)
        self.title_box.SetFont(ui_font())
        self.title_box.SetBackgroundColour(theme["search"])
        self.title_box.SetForegroundColour(theme["search_text"])
        self.title_box.Bind(wx.EVT_TEXT_ENTER, lambda event: self.end_edit(id, True))
        self.title_box.Bind(wx.EVT_KEY_DOWN, lambda event: self.on_title_key(event, id))
        self.title_box.Bind(wx.EVT_KILL_FOCUS, lambda event: (event.Skip(), self.end_edit(id, True)))
        self.title_box.SelectAll()
        self.title_box.SetFocus()

    def on_title_key(self, event, id):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.end_edit(id, False)
        else:
            event.Skip()

    def end_edit(self, id, save):
        if not self.title_box:    # kutu kapanırken odağı kaybeder, buraya ikinci kez gelinir
            return
        box, self.title_box = self.title_box, None
        title = box.GetValue().strip()
        had_focus = box.HasFocus()
        box.Hide()
        wx.CallAfter(box.Destroy)    # kutunun kendi olayı bitsin
        if had_focus:
            self.SetFocus()
        if save and title != self.titles[id]:
            self.actions.rename_page(id, title)
