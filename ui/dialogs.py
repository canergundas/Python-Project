"""Pencerenin ortak küçük parçaları: açılan menü, soru ve hata kutusu."""
import wx


def show_menu(window, items, position=wx.DefaultPosition):
    """items: (ad, işlev) listesi; None ayırıcıdır, işlevi None olan satır yalnızca yazıdır."""
    menu = wx.Menu()
    for item in items:
        if item is None:
            menu.AppendSeparator()
            continue
        label, action = item
        entry = menu.Append(wx.ID_ANY, label.replace("&", "&&"))
        if action:
            # CallAfter: işlev, menüyü açan düğmeyi silebilir; önce menü kapansın
            menu.Bind(wx.EVT_MENU, lambda event, action=action: wx.CallAfter(action), entry)
        else:
            entry.Enable(False)
    window.PopupMenu(menu, position)
    menu.Destroy()


def ask(parent, message, title, yes):
    """yes: onay düğmesinin yazısı. wx.MessageBox koyu temaya uymadığı için Generic olanı kullanılır."""
    with wx.GenericMessageDialog(parent, message, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING) as dialog:
        dialog.SetYesNoLabels(yes, "Vazgeç")
        return dialog.ShowModal() == wx.ID_YES


def show_error(parent, message):
    with wx.GenericMessageDialog(parent, message, "Notion Klon", wx.OK | wx.ICON_ERROR) as dialog:
        dialog.ShowModal()
