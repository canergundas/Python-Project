# Notion Clone

A desktop note-taking app with nested pages and block-based content, written in Python with `wxPython` and `sqlite3`.

## Contents

- [Download](#download)
- [Features](#features)
- [Installation](#installation)
- [Running](#running)
- [Tests](#tests)
- [Project structure](#project-structure)
- [Packaging](#packaging)
- [Known limitations](#known-limitations)
- [AI usage](#ai-usage)

## Download

**[Download the latest release](https://github.com/canergundas/Python-Project/releases/latest)**

On the release page, choose the file for your computer under **Assets**. You do not need to install Python.

| Computer | File |
|---|---|
| Windows | `NotionClone.exe` |
| Mac with an Apple chip (M1 or newer) | `NotionClone-mac-apple-silicon.zip` |
| Mac with an Intel processor | `NotionClone-mac-intel.zip` |
| Linux (64-bit Intel or AMD) | `NotionClone-linux.tar.gz` |

To see which Mac you have, open the Apple menu and choose **About This Mac**.

### Windows

1. Open `NotionClone.exe`.
2. Windows may show a warning because the file is not signed. Choose **More info**, then **Run anyway**.

### Mac

You need macOS 11 or newer.

1. Open the `.zip` file and move `NotionClone` to your **Applications** folder.
2. Open `NotionClone`. The first time, macOS blocks it because it is not signed. Click **Done**, not **Move to Trash**.
3. Open **System Settings**, then **Privacy & Security**. Scroll down and click **Open Anyway** next to the message about `NotionClone`. The button stays there for about an hour.
4. Enter your password to confirm. After this, the program opens normally.

### Linux

You need Ubuntu 24.04, Debian 13, Fedora 40 or a newer version, with a desktop.

1. Unpack the file: `tar -xzf NotionClone-linux.tar.gz`
2. Start the program: `./NotionClone`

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

On a Mac, press `Cmd` instead of `Ctrl`, and `Option` instead of `Alt`.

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

These tests start the real program with an empty notes file, press keys, click, and check what was saved. They cover the command line, pages, page passwords and writing.

```bash
.venv/bin/python e2e               # all of them, about a minute on Linux and three on Windows
.venv/bin/python e2e test_pages    # one file
```

- **Windows:** the tests use your real keyboard and mouse, so do not touch them until the tests end.
- **Mac:** the tests also use your real keyboard and mouse. Allow your terminal under **Accessibility** and **Screen Recording** in **Privacy & Security**.
- **Linux:** the tests run on their own hidden screen. Install it once with `sudo apt-get install xvfb openbox`.
- The screen of every failed test is saved in `e2e/screenshots`.

GitHub Actions runs the unit tests on Windows, and the end-to-end tests on Windows, Linux and both kinds of Mac, after every push that changes more than Markdown files.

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

**Linux** (makes `dist/NotionClone`):

```bash
.venv/bin/pyinstaller --onefile --windowed --name NotionClone main.py
```

**macOS** (makes `dist/NotionClone.app`):

```bash
.venv/bin/pyinstaller --onedir --windowed --name NotionClone main.py
```

Each package runs only on the kind of computer it was built on.

When the tests run on GitHub Actions, they also build the Windows, Linux and Mac packages and test them. To publish a new version:

1. Open the latest run of `main` on the [Actions page](https://github.com/canergundas/Python-Project/actions) and download the four `NotionClone` files under **Artifacts**.
2. Attach them to a [new release](https://github.com/canergundas/Python-Project/releases/new).
3. Replace `NotionClone.exe` in the repository with the new one.

To test a package on your own computer:

```powershell
$env:NOTION_CLONE_EXE = "dist\NotionClone.exe"
.venv\Scripts\python e2e test_pages test_writing
```

## Known limitations

- `Ctrl+Shift` with a digit changes the type of a block. On a Mac, `Cmd+Shift+3`, `4` and `5` take a screenshot instead, so choose heading 3, to-do list and bulleted list from the `/` menu.
- Blocks are selected as a whole. A selection cannot start in the middle of one block and end in the middle of another, because each block is a separate text box.

## AI usage

We used [Claude](https://claude.com), the AI assistant made by Anthropic, while working on this project. Claude helped us with:

- writing the automated tests and the GitHub Actions workflow
- finding and fixing bugs
- translating the project from Turkish into English
- bringing the code in line with Python conventions

We decided what to build, gave Claude the tasks and reviewed the results. We are responsible for the code.
