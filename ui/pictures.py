"""Görsel dosyası seçme, okuma ve istenen boyda çizme."""
import io
from pathlib import Path

import wx

from ui.dialogs import show_error

FILES = "Görseller (*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp)|*.png;*.jpg;*.jpeg;*.gif;*.bmp;*.webp"
LARGEST = 20 * 1024 * 1024    # bayt


def read_image(data):
    """Dosya içeriğinden wx.Image; görsel değilse None."""
    if not data:
        return None
    silent = wx.LogNull()    # wx bozuk dosyada kendi hata penceresini açmasın
    image = wx.Image(io.BytesIO(data))
    del silent
    return image if image.IsOk() else None


def pick_image(parent, images):
    """Dosya seçtirir, görseli veritabanına ekler ve id'sini döndürür; vazgeçilirse ya da okunamazsa None."""
    with wx.FileDialog(parent, "Görsel seç", "", "", FILES, wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dialog:
        return add_file(parent, images, dialog.GetPath()) if dialog.ShowModal() == wx.ID_OK else None


def add_file(parent, images, path):
    try:
        data = Path(path).read_bytes()
    except OSError as err:
        show_error(parent, f"Dosya okunamadı: {err}")
        return None
    if len(data) > LARGEST:
        show_error(parent, "Görsel en çok 20 MB olabilir.")
    elif read_image(data) is None:
        show_error(parent, "Bu dosya bir görsel değil.")
    else:
        return images.add(data)
    return None


def fill_area(image, width, height):
    """Görseli alanı tam dolduracak kadar ölçekler, taşan kenarları keser."""
    scale = max(width / image.GetWidth(), height / image.GetHeight())
    size = max(round(image.GetWidth() * scale), width), max(round(image.GetHeight() * scale), height)
    image = image.Scale(*size, wx.IMAGE_QUALITY_HIGH)
    return image.GetSubImage(wx.Rect((size[0] - width) // 2, (size[1] - height) // 2, width, height))
