"""Keeps one notes file from being open in two windows.

Each window saves the whole page, so the second one would overwrite what the first one wrote.
"""

import hashlib
import os
from pathlib import Path

import wx


def claim_notes(path: Path) -> wx.SingleInstanceChecker | None:
    """Marks the notes file as open; None if another window of this user has it open.

    The mark lasts as long as the returned object, so keep it until the program ends.
    """
    # The same file must give the same name, however its path was written
    full_path = os.path.normcase(path.resolve())
    name = ".NotionClone-" + hashlib.sha256(full_path.encode()).hexdigest()[:16]
    silent = wx.LogNull()  # after a crash wx would report the old mark that it cleans up
    checker = wx.SingleInstanceChecker(name)
    del silent
    return None if checker.IsAnotherRunning() else checker
