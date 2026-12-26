"""Runs the real program and uses it like a person.

Presses keys, clicks the mouse and looks at the screen.

The tests know nothing about the code inside the program. They start `main.py` in its own process,
send operating system key and mouse events, and read the result from the SQLite file.

When the environment variable NOTION_CLONE_EXE holds the path of a packaged program, they start
that instead. The path can be relative to the project folder.
"""

import atexit
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

import wx

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS = Path(__file__).resolve().parent / "screenshots"  # the screen of every failed test
PACKAGE = os.environ.get("NOTION_CLONE_EXE")  # the packaged program to test instead of main.py
TIMEOUT = 15  # seconds to wait for a result before the test fails
STILL = 0.3  # the screen counts as still when it has not changed for this long
SCREEN = (1600, 1000)
SMALL = (200, 125)  # screenshots are compared at this size
CARET = 12  # pixels of the small screenshot that a blinking caret may change
LINUX = sys.platform.startswith("linux")
MAC = sys.platform == "darwin"
TITLE_BAR = 20 if LINUX else 28 if MAC else 31  # height of the window's title bar


def start_hidden_screen():
    """On Linux the tests use their own invisible screen, so they never touch the user's windows.

    Returns the file in which Xvfb keeps the pixels of that screen.
    """
    for tool in ("Xvfb", "openbox"):
        if not shutil.which(tool):
            raise unittest.SkipTest(f"{tool} is missing: sudo apt-get install xvfb openbox")
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    read_end, write_end = os.pipe()
    subprocess.Popen(
        [
            "Xvfb",
            "-displayfd",
            str(write_end),
            "-screen",
            "0",
            "{}x{}x24".format(*SCREEN),
            "-nolisten",
            "tcp",
            "-fbdir",
            folder.name,
            "-terminate",
        ],  # ends by itself after wx, its last user, is gone
        pass_fds=[write_end],
        stderr=subprocess.DEVNULL,
    )
    os.close(write_end)
    with os.fdopen(read_end) as pipe:
        os.environ["DISPLAY"] = ":" + pipe.readline().strip()
    os.environ["GDK_BACKEND"] = "x11"
    # The desktop services of a real login do not run on this screen; without these lines GTK
    # can wait for them
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = "disabled:"
    os.environ["NO_AT_BRIDGE"] = "1"
    # Gives windows focus, like a real desktop
    windows = subprocess.Popen(["openbox"], stderr=subprocess.DEVNULL)
    atexit.register(windows.terminate)
    return Path(folder.name) / "Xvfb_screen0"


SCREEN_FILE = start_hidden_screen() if LINUX else None
app = wx.App()
keyboard = mouse = wx.UIActionSimulator()


def screenshot():
    if LINUX:  # wx.ScreenDC keeps returning its first picture here when another program draws
        width, height = SCREEN
        pixels = SCREEN_FILE.read_bytes()[-4 * width * height :]  # blue, green, red, unused
        colors = bytearray(3 * width * height)
        colors[0::3], colors[1::3], colors[2::3] = pixels[2::4], pixels[1::4], pixels[0::4]
        return wx.Image(width, height, bytes(colors))
    if MAC:  # wx.ScreenDC gives an empty picture here
        with tempfile.TemporaryDirectory() as folder:
            file = str(Path(folder) / "screen.png")
            subprocess.run(["screencapture", "-x", file], check=True)
            return wx.Image(file)
    width, height = wx.GetDisplaySize()
    bitmap = wx.Bitmap(width, height)
    memory = wx.MemoryDC(bitmap)
    memory.Blit(0, 0, width, height, wx.ScreenDC(), 0, 0)
    memory.SelectObject(wx.NullBitmap)
    return bitmap.ConvertToImage()


def system_events(command, *arguments):
    """Sends keys on a Mac, where wx.UIActionSimulator loses signs and modifier keys."""
    script = f'on run argv\ntell application "System Events" to {command}\nend run'
    subprocess.run(
        ["osascript", "-e", script, "--", *arguments], check=True, stdout=subprocess.DEVNULL
    )


def press_on_mac(names, key, times):
    keys = f"key code {MAC_KEYS[key]}" if key in MAC_KEYS else f'keystroke "{key.lower()}"'
    modifiers = ", ".join(
        {"Ctrl": "command down", "Shift": "shift down", "Alt": "option down"}[name]
        for name in names
    )
    for _ in range(times):
        system_events(f"{keys} using {{{modifiers}}}")


def small_screenshot():
    data = bytes(screenshot().Scale(*SMALL).ConvertToGreyscale().GetData())
    return data[::3]


def difference(first, second):
    """Positions of the pixels that differ between two small screenshots."""
    return [i for i, (a, b) in enumerate(zip(first, second)) if abs(a - b) > 8]


def wait_until(condition, message="the expected result"):
    """Returns the first true value of condition(); fails the test if there is none in time."""
    end = time.monotonic() + TIMEOUT
    while time.monotonic() < end:
        value = condition()
        if value:
            return value
        wx.MilliSleep(50)
    raise AssertionError(
        f"Waited {TIMEOUT} seconds for {message() if callable(message) else message}"
    )


def wait_until_still():
    """Waits until the program has finished drawing."""
    last, since = small_screenshot(), time.monotonic()

    def is_still():
        nonlocal last, since
        now = small_screenshot()
        if len(difference(last, now)) > CARET:
            last, since = now, time.monotonic()
        return time.monotonic() - since > STILL

    wait_until(is_still, "the screen to stop changing")


class DesktopCase(unittest.TestCase):
    """Every test gets an empty folder.

    `self.start()` opens the program with a notes file in it.
    """

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "notes.db"
        self.process = None
        self.addCleanup(self.stop)
        self.addCleanup(self.save_screenshot)  # runs before stop, while the window is still open

    # --- The program ---

    def python(self, script, *arguments):
        """How to run one of the project's scripts away from the user's own files."""
        environment = {
            **os.environ,
            "HOME": str(self.folder),
            "USERPROFILE": str(self.folder),
            "PYTHONIOENCODING": "utf-8",
        }
        if PACKAGE and script == "main.py":
            command = [str(ROOT / PACKAGE)]
        else:
            command = [sys.executable, "-X", "faulthandler", str(ROOT / script)]
        return {
            "args": [*command, *map(str, arguments)],
            "env": environment,
            "cwd": self.folder,
        }

    def run_script(self, script, *arguments):
        """Runs a script to its end, for scripts that open no window."""
        return subprocess.run(
            **self.python(script, *arguments), capture_output=True, encoding="utf-8", timeout=60
        )

    def start(self):
        self.start_with(self.file)

    def start_with(self, *arguments):
        """Opens the program with these command line arguments and waits for its window."""
        before = small_screenshot()
        self.log = (self.folder / "log.txt").open("w+", encoding="utf-8")  # noqa: SIM115 - closed below
        self.addCleanup(self.log.close)
        self.process = subprocess.Popen(
            **self.python("main.py", *arguments), stdout=self.log, stderr=self.log
        )

        def is_open():
            if self.process.poll() is not None:
                self.fail(
                    f"The program closed by itself with code "
                    f"{self.process.returncode}:\n{self.read_log()}"
                )
            return len(difference(before, small_screenshot())) > 0.2 * len(before)

        wait_until(is_open, lambda: f"the window to open. The program printed:\n{self.read_log()}")
        wait_until_still()
        self.maximize(before)

    def maximize(self, before):
        """Maximizes the window, so that all of it is visible and its place is known."""
        if MAC:
            left, top, width, height = self.window = wx.Display().GetClientArea()
            window = f"window 1 of {self.bring_to_front(self.process)}"
            system_events(f"set position of {window} to {{{left}, {top}}}")
            system_events(f"set size of {window} to {{{width}, {height}}}")
            wait_until_still()
            return
        # The window is where the screen has changed
        changed = difference(before, small_screenshot())
        left = min(i % SMALL[0] for i in changed) * wx.GetDisplaySize().width // SMALL[0]
        top = min(changed) // SMALL[0] * wx.GetDisplaySize().height // SMALL[1]
        mouse.MouseMove(left + 300, top + TITLE_BAR // 2)
        mouse.MouseDblClick()
        wait_until_still()
        self.window = wx.Display().GetClientArea()  # the screen without the taskbar

    def bring_to_front(self, process):
        """On a Mac, a program started by another program can stay behind the open windows.

        Returns the name of the program for system_events().
        """
        name = f"(first process whose unix id is {process.pid})"
        if MAC:
            system_events(f"set frontmost of {name} to true")
        return name

    def close(self):
        """Closes the window like a user and checks that the program ended without an error."""
        self.press("Ctrl+Q" if MAC else "Alt+F4")  # wx.MOD_CONTROL is Cmd on a Mac
        try:
            code = self.process.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            self.fail("The program did not close")
        self.assertEqual(code, 0, self.read_log())
        self.check_no_error()

    def restart(self):
        self.close()
        self.start()

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()

    def read_log(self):
        self.log.seek(0)
        return self.log.read()

    def check_no_error(self):
        """An error in an event handler or while drawing is only printed and the program goes on.

        The tests must not miss it.
        """
        for sign in ("Traceback", "drawing failure"):
            self.assertNotIn(sign, self.read_log())

    def run(self, result=None):
        self.result = result or self.defaultTestResult()
        return super().run(self.result)

    def save_screenshot(self):
        if any(test is self for test, _ in self.result.failures + self.result.errors):
            SCREENSHOTS.mkdir(exist_ok=True)
            screenshot().SaveFile(str(SCREENSHOTS / f"{self.id()}.png"), wx.BITMAP_TYPE_PNG)

    # --- Keyboard and mouse ---

    def press(self, keys, times=1):
        """keys: a key with its modifiers, such as "Ctrl+Shift+N", "Enter" or "Alt+Left".

        On a Mac, Ctrl means the Cmd key, as in wxPython.
        """
        *names, key = keys.split("+")
        if MAC:
            press_on_mac(names, key, times)
            wait_until_still()
            return
        modifiers = sum(
            {"Ctrl": wx.MOD_CONTROL, "Shift": wx.MOD_SHIFT, "Alt": wx.MOD_ALT}[name]
            for name in names
        )
        code = KEYS.get(key) or ord(key)
        for _ in range(times):
            keyboard.Char(code, modifiers)
            wx.MilliSleep(30)
        wait_until_still()

    def type(self, text):
        """Types letters, digits and signs of an English keyboard."""
        if MAC:
            system_events("keystroke (item 1 of argv)", text)
            return
        for letter in text:
            keyboard.Text(letter)
            wx.MilliSleep(15)

    def click(self, x, y):
        mouse.MouseMove(x, y)
        wx.MilliSleep(50)
        mouse.MouseClick()
        wait_until_still()

    def click_page(self, number):
        """Clicks a page in the sidebar. The first one is 0; the program must have no favorites."""
        self.click(self.window.left + 120, self.window.top + TITLE_BAR + 126 + 30 * number)

    def click_trash(self):
        self.click(self.window.left + 70, self.window.bottom - 26)

    # --- The notes file ---

    def query(self, sql, *values):
        with closing(sqlite3.connect(self.file, timeout=5)) as db:
            return db.execute(sql, values).fetchall()

    def titles(self):
        """Titles of the pages that are not in the trash."""
        return [
            title
            for (title,) in self.query("SELECT title FROM page WHERE deleted = 0 ORDER BY id")
        ]

    def blocks(self, title):
        return self.query(
            "SELECT type, text FROM block "
            "WHERE page_id = (SELECT id FROM page WHERE title = ?) ORDER BY pos",
            title,
        )

    def open_page(self):
        """Title of the page that was opened last."""
        rows = self.query("SELECT title FROM page WHERE opened != '' ORDER BY opened DESC LIMIT 1")
        return rows[0][0] if rows else None

    def wait_for(self, read, expected):
        """Waits until read() returns expected; the program saves shortly after the last key."""
        end = time.monotonic() + TIMEOUT
        while (found := read()) != expected and time.monotonic() < end:
            wx.MilliSleep(100)
        self.assertEqual(found, expected)

    def setting(self, name):
        rows = self.query("SELECT value FROM setting WHERE name = ?", name)
        return json.loads(rows[0][0]) if rows else None

    def add_page(self, title, *lines):
        """Makes a page with the keyboard: its title, then its lines."""
        self.press("Ctrl+N")
        self.type(title)
        for line in lines:
            self.press("Enter")
            self.type(line)
        self.wait_for(lambda: title in self.titles(), True)


KEYS = {
    "Enter": wx.WXK_RETURN,
    "Tab": wx.WXK_TAB,
    "Escape": wx.WXK_ESCAPE,
    "Backspace": wx.WXK_BACK,
    "Delete": wx.WXK_DELETE,
    "Left": wx.WXK_LEFT,
    "Right": wx.WXK_RIGHT,
    "Up": wx.WXK_UP,
    "Down": wx.WXK_DOWN,
    "Home": wx.WXK_HOME,
    "End": wx.WXK_END,
    "F2": wx.WXK_F2,
    "F4": wx.WXK_F4,
}
MAC_KEYS = {
    "1": 18,  # as a sign, System Events would leave Shift out
    "Enter": 36,
    "Tab": 48,
    "Escape": 53,
    "Backspace": 51,
    "Delete": 117,
    "Left": 123,
    "Right": 124,
    "Down": 125,
    "Up": 126,
    "Home": 115,
    "End": 119,
    "F2": 120,
}
