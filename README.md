# Notion Clone

A desktop note-taking app with nested pages and block-based content, written in Python with `wxPython` and `sqlite3`.

## Contents

- [Download for Windows](#download-for-windows)
- [Features](#features)
- [Installation](#installation)
- [Running](#running)
- [Tests](#tests)
- [Project structure](#project-structure)
- [Packaging](#packaging)
- [Known limitations](#known-limitations)
- [AI usage](#ai-usage)

## Download for Windows

**[Download the latest release](https://github.com/canergundas/Python-Project/releases/latest)**

1. On the release page, click `NotionClone.exe` under **Assets**.
2. Open the downloaded file. You do not need to install Python or anything else.
3. Windows may show a warning because the file is not signed. Choose **More info**, then **Run anyway**.

On macOS and Linux, follow the [installation steps](#installation) instead.

## Features

- **Nested pages:** add, rename, duplicate and delete pages and subpages, and move them by drag and drop.
- **Autosave:** saves 0.8 seconds after the last key, and immediately when you switch pages or close the window. If a save fails, for example because the file is locked, your text stays on the screen and the program tries again.
- **Block editor:** a `/` menu, nested blocks, tables, images, text styles and colors, block selection, dragging and undo.
- **Databases:** a page can be a table, board, calendar, list or gallery, with its subpages as rows. It has properties, several filters and sorts at once, and CSV import and export.
- **Search that knows Turkish:** matches `İ`, `I` and `ı` correctly (`ISI` finds `ısı`, `istanbul` finds `İstanbul`) and treats special characters such as `%50` as plain text.
- **Page links:** `[[` links to another page. The link keeps working when that page is renamed.
- **Page passwords:** opt-in password lock per page (also protects its subpages) from the top bar or sidebar menu.
- **Page look:** icon, cover, font, full width, and a light and a dark theme.
- **Version history:** keeps older versions of a page and restores them.
- **Trash:** deleted pages go to the trash with their subpages. You can restore them or delete them permanently.
- **Markdown:** exports a page to `.md` and imports it back.
- **Daily backup:** the last 7 daily copies are kept next to the notes file.

| Shortcut | Action |
|---|---|
| `Ctrl+N` | New page |
| `Ctrl+Shift+N` | New subpage |
| `Ctrl+K` | Search |
| `Ctrl+Z`, `Ctrl+Shift+Z` | Undo, redo |
| `Alt+Left`, `Alt+Right` | Back, forward |
| `Ctrl+\` | Show or hide the sidebar |
| `Ctrl+Shift+L` | Light or dark theme |

On a Mac, press `Cmd` instead of `Ctrl`.

## Installation

These steps are for running the program from its source code. You need Python 3.11 or newer. `wxPython` 4.4.0 is the only package to install; `sqlite3` and `unittest` come with Python.

### Windows (PowerShell)

```powershell
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

### macOS and Linux

```bash
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Linux, wxPython also needs a few system libraries. On Ubuntu 24.04:

```bash
sudo apt-get install libnotify4 libwebkit2gtk-4.1-0 libjavascriptcoregtk-4.1-0 libegl1 libopengl0 libxtst6 libsdl2-2.0-0
```

## Running

The commands below are for macOS and Linux. On Windows, write `.venv\Scripts\python` instead of `.venv/bin/python`.

```bash
.venv/bin/python main.py             # opens your own notes
.venv/bin/python main.py test.db     # opens another notes file, or makes it
```

Your notes are in `NotionClone/notes.db` in your home folder, and the backups are in `NotionClone/notes-backup`. If you used the earlier Turkish version, the program keeps using your existing `NotionKlon/notlar.db`.

A notes file can be open in only one window at a time, so that two windows cannot overwrite each other.

To try the program with sample content:

```bash
.venv/bin/python demo_data.py demo.db
.venv/bin/python main.py demo.db
```

## Tests

### Unit tests

```bash
.venv/bin/python -m unittest -v
```

These tests expect Windows fonts. On Linux, some font and drawing checks in `test_editor` and `test_widgets` fail.

### End-to-end tests

These tests start the real program with an empty notes file, press keys, click, and check what was saved. They cover the command line, pages and writing.

```bash
.venv/bin/python e2e               # all of them, about a minute on Linux and three on Windows
.venv/bin/python e2e test_pages    # one file
```

- **Windows:** the tests use your real keyboard and mouse, so do not touch them until the tests end.
- **Linux:** the tests run on their own hidden screen. Install it once with `sudo apt-get install xvfb openbox`.
- The screen of every failed test is saved in `e2e/screenshots`.

GitHub Actions runs the unit tests on Windows and the end-to-end tests on Windows and Linux after every push that changes more than Markdown files.

## Project structure

| Path | Contents |
|---|---|
| `main.py` | Starts the program |
| `core/` | Data and rules: pages, blocks, databases, import and export. Knows nothing about the screen |
| `ui/` | Windows, drawing and events. Contains no SQL |
| `tests/` | Unit tests |
| `e2e/` | End-to-end tests |
| `demo_data.py` | Makes sample content |
| `docs/` | Plan, team rules and work journal |

The code follows [PEP 8](https://peps.python.org/pep-0008/) with lines of at most 99 characters. To check it, install [Ruff](https://docs.astral.sh/ruff/) with `pip install ruff` and run `ruff check .` and `ruff format .`. The settings are in `pyproject.toml`.

## Packaging

PyInstaller is needed only to build a package:

```bash
.venv/bin/python -m pip install pyinstaller
```

**Windows** (makes `dist\NotionClone.exe`):

```powershell
.venv\Scripts\pyinstaller --onefile --windowed --name NotionClone main.py
```

**macOS** (makes `dist/NotionClone.app`):

```bash
.venv/bin/pyinstaller --onedir --windowed --name NotionClone main.py
```

When the tests run on GitHub Actions, they also build the Windows package and test it. To publish a new version, open the latest run of `main` on the [Actions page](https://github.com/canergundas/Python-Project/actions), download `NotionClone-windows`, attach the `NotionClone.exe` inside it to a [new release](https://github.com/canergundas/Python-Project/releases/new) and replace the one in the repository. To test a package on your own computer:

```powershell
$env:NOTION_CLONE_EXE = "dist\NotionClone.exe"
.venv\Scripts\python e2e test_pages test_writing
```

## Known limitations

- Blocks are selected as a whole. A selection cannot start in the middle of one block and end in the middle of another, because each block is a separate text box.

## AI usage

We used [Claude](https://claude.com), the AI assistant made by Anthropic, while working on this project. Claude helped us with:

- writing the automated tests and the GitHub Actions workflow
- finding and fixing bugs
- translating the project from Turkish into English
- bringing the code in line with Python conventions

We decided what to build, gave Claude the tasks and reviewed the results. We are responsible for the code.
