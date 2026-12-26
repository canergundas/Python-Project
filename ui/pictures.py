"""Choosing, reading and drawing image files at the size needed."""

import io
from pathlib import Path

import wx

from ui.dialogs import show_error

FILES = "Images (*.png;*.jpg;*.jpeg;*.gif;*.bmp)|*.png;*.jpg;*.jpeg;*.gif;*.bmp"


def read_image(data):
    """A wx.Image from the content of a file; None if it is not an image."""
    if not data:
        return None
    silent = wx.LogNull()  # wx must not open its own error window for a damaged file
    image = wx.Image(io.BytesIO(data))
    del silent
    return image if image.IsOk() else None


def pick_image(parent, images):
    """Asks for a file, adds the image to the database and returns its name.

    None if cancelled or unreadable.
    """
    with wx.FileDialog(
        parent, "Choose image", "", "", FILES, wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
    ) as dialog:
        return (
            add_file(parent, images, dialog.GetPath()) if dialog.ShowModal() == wx.ID_OK else None
        )


def add_file(parent, images, path):
    try:
        return images.add(Path(path).read_bytes())
    except (OSError, ValueError) as err:
        show_error(parent, f"Could not add the image: {err}")
        return None


def fill_area(image, width, height):
    """Scales the image to fill the area completely and cuts off the edges that stick out."""
    scale = max(width / image.GetWidth(), height / image.GetHeight())
    size = (
        max(round(image.GetWidth() * scale), width),
        max(round(image.GetHeight() * scale), height),
    )
    image = image.Scale(*size, wx.IMAGE_QUALITY_HIGH)
    return image.GetSubImage(
        wx.Rect((size[0] - width) // 2, (size[1] - height) // 2, width, height)
    )
