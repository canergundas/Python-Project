"""The bar above the page: page path on the left; save error, star and "⋯" on the right."""

import wx

from ui.theme import PATH_HEIGHT, px
from ui.theme import THEME as theme
from ui.widgets import FlatButton, ui_font

LONGEST = 24  # a title in the path shows at most this many letters


def shorten(title):
    title = title.strip() or "Untitled"
    return title if len(title) <= LONGEST else title[: LONGEST - 1] + "…"


class TopBar(wx.Panel):
    def __init__(self, parent, frame):
        """frame: the main window.

        open_page, go, toggle_sidebar, toggle_favorite and page_menu.show are used.
        """
        super().__init__(parent, size=(-1, PATH_HEIGHT))
        self.SetBackgroundColour(theme["back"])
        self.frame = frame
        self.show_sidebar = self.button(
            "", "right", frame.toggle_sidebar, "Show sidebar (Ctrl+\\)"
        )
        self.show_sidebar.Hide()
        self.back = self.button("", "back", lambda: frame.go(-1), "Back (Alt+Left)")
        self.forward = self.button("", "forward", lambda: frame.go(1), "Forward (Alt+Right)")
        path_panel = wx.Panel(self)
        path_panel.SetBackgroundColour(theme["back"])
        self.path = wx.BoxSizer(wx.HORIZONTAL)
        path_panel.SetSizer(self.path)
        self.error = wx.StaticText(self)
        self.error.SetFont(ui_font())
        self.error.SetForegroundColour(theme["red"])
        self.lock_btn = self.button("", "lock", frame.lock_action, "Lock with password")
        self.star = self.button(
            "", "star", frame.toggle_favorite, "Add to or remove from favorites"
        )
        self.more = self.button("", "more", frame.page_menu.show, "Page menu")

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        for window in (self.show_sidebar, self.back, self.forward):
            sizer.Add(window, 0, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(8))
        sizer.Add(path_panel, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, px(8))
        # In a narrow window the end of the path is cut; the error and the buttons are always
        # visible
        sizer.SetItemMinSize(path_panel, 0, px(28))
        for window in (self.error, self.lock_btn, self.star, self.more):
            sizer.Add(window, 0, wx.ALIGN_CENTRE_VERTICAL | wx.RIGHT, px(8))
        self.SetSizer(sizer)

    def button(self, label, icon, action, tip="", parent=None):
        button = FlatButton(parent or self, label, icon)
        button.color = "text"
        button.SetToolTip(tip)
        button.Bind(wx.EVT_BUTTON, lambda event: action())
        return button

    def show_page(self, pages, favorite, lock_state="", lock_tip=""):
        """pages: list of (id, title, icon) from the top level to the open page.

        Empty if there is no page.
        """
        # Like Notion: the middle of a long path becomes "…", which opens the last hidden page
        if len(pages) > 3:
            pages = [pages[0], (pages[-3][0], "…", ""), *pages[-2:]]
        panel = self.path.GetContainingWindow()
        self.Freeze()
        self.path.Clear(delete_windows=True)
        for n, (page_id, title, icon) in enumerate(pages):
            if n:
                slash = wx.StaticText(panel, label="/")
                slash.SetFont(ui_font())
                slash.SetForegroundColour(theme["faint"])
                self.path.Add(slash, 0, wx.ALIGN_CENTRE_VERTICAL)
            # CallAfter: the clicked button is deleted when the new page opens, so its event must
            # end first
            button = self.button(
                shorten(title),
                icon,
                lambda page_id=page_id: wx.CallAfter(self.frame.open_page, page_id),
                parent=panel,
            )
            self.path.Add(button, 0, wx.ALIGN_CENTRE_VERTICAL)
        if lock_state == "locked":
            self.lock_btn.icon, self.lock_btn.color = "lock", "yellow"
            self.lock_btn.SetToolTip(lock_tip or "Page is locked")
        elif lock_state == "unlocked":
            self.lock_btn.icon, self.lock_btn.color = "unlock", "accent"
            self.lock_btn.SetToolTip(lock_tip or "Password options")
        elif lock_state == "inherited":
            self.lock_btn.icon, self.lock_btn.color = "unlock", "faint"
            self.lock_btn.SetToolTip(lock_tip or "Protected by parent page")
        else:
            self.lock_btn.icon, self.lock_btn.color = "lock", "text"
            self.lock_btn.SetToolTip(lock_tip or "Lock with password")
        self.star.icon = "star_on" if favorite else "star"
        self.star.color = "yellow" if favorite else "text"
        for button in (self.lock_btn, self.star, self.more):
            button.Show(bool(pages))
            button.Refresh()
        self.Layout()
        panel.Layout()
        self.Thaw()

    def set_error(self, message):
        if message != self.error.GetLabel():
            self.error.SetLabel(message)
            self.Layout()
