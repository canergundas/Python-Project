# Notion clone: shared plan

Two-person version · Python + wxPython + SQLite · 24 December 2026

**Goal:** a desktop note-taking application with nested pages, content written in blocks, and automatic saving.

This file is the shared part that both people read. The tasks and tests are in two separate files:

- **Part A, Editor:** [part-a-editor.md](part-a-editor.md)
- **Part B, Data and window:** [part-b-data-and-window.md](part-b-data-and-window.md)

## 1. Desktop or web?

**Decision: desktop, wxPython.** The web is not a more productive choice for this project.

| | wxPython desktop | Web with Python (NiceGUI, Reflex, Flask) |
|---|---|---|
| Block editor | Enter, Backspace and the cursor are handled in Python | These happen in the browser; controlling the cursor and keys needs JavaScript |
| Share of Python | All of the application code | The editor shifts to JavaScript |
| The teacher's suggestion | Fits | Does not fit |
| Explaining line by line | One language, one program | The browser, the server and the communication between them must also be explained |
| Appearance | Plainer | Easier to make beautiful |

The web's only clear advantage is appearance. In return, the most important part of the project would no longer be in Python.

## 2. Scope

What comes next is in [roadmap.md](roadmap.md). The full list of Notion's features, which ones we built and which ones we will not: [scope.md](scope.md). Sections 1-3 are A's work, Section 4 is B's. A wrote Section 5 (the database) and B connects it to the window.

## 3. Tools

| Purpose | Tool | Source |
|---|---|---|
| Interface | wxPython 4.4.0 | The only application library to install |
| Database | `sqlite3` | Comes with Python |
| Tests | `unittest` | Comes with Python |
| `.exe` package | PyInstaller | Only when packaging |

SQL is written only for `sqlite3`, inside Python files. There is no HTML, CSS or JavaScript.

## 4. Files and their owners

```text
main.py              B    starts the application
core/document.py     A    block operations, undo
core/styles.py       A    text styles (bold, italic...)
core/markdown.py     A    converting to and from Markdown
core/database.py     A    database: properties, filters, sorting
core/links.py        A    page links
core/csv_file.py     A    converting a database to and from CSV
core/table.py        A    simple table block
core/images.py       A    images on pages
core/export.py       B    writing all pages to a Markdown folder
core/backup.py       B    daily backup
core/notes_file.py   B    where the notes file is kept
core/history.py      A    old versions of a page
core/page_look.py     A    cover, font, width
core/password.py      -    opt-in per-page password locks
core/emojis.py       A    the emojis in the icon picker and their names
core/settings.py     A    theme, window and last page
core/store.py        B    database, search
ui/editor.py         A    lays out the blocks, keyboard and focus
ui/block_row.py      A    how a single block looks
ui/slash_menu.py     A    the "/" and "[[" menu
ui/text_box.py       A    text box that grows with its text
ui/simple_table.py   A    the cells of the simple table block
ui/picture.py        A    image block
ui/pictures.py       A    choosing and reading an image file
ui/block_menu.py     A    the ⋮⋮ menu
ui/format_bar.py     A    the format bar shown when text is selected
ui/menu.py           A    the class behind all menus
ui/popup.py          A    the shell of the small popup windows
ui/emoji_picker.py   A    icon picker window
ui/date_picker.py    A    date picker window
ui/page_head.py      A    the page's icon and cover
ui/database_view.py  A    database screen: tabs, menus, board and list
ui/table.py          A    the table view of a database
ui/calendar_view.py  A    calendar view
ui/gallery.py        A    gallery view
ui/properties.py     A    the properties below the name on a row page
ui/options.py        A    the menu of select values
ui/filter_bar.py     A    filter and sort menus and chips
ui/history_dialog.py A    version history window
ui/lock_view.py      -    password screen shown for locked pages
ui/card_list.py      A    list that draws cards; used by the database and history
ui/widgets.py        A    shared drawing and the borderless button
ui/theme.py          A    light and dark colors; all windows take them from here
ui/main_frame.py     B    main window, autosave
ui/sidebar.py        B    sidebar and page operations
ui/page_list.py      B    page list (draws itself): nesting, dragging, renaming
ui/top_bar.py        B    page path, star, "⋯", save error
ui/page_menu.py      B    the "⋯" menu: history, database, Markdown
ui/result_list.py    B    the shared shell and list of windows with a search box
ui/quick_find.py     B    the Ctrl+K window
ui/trash_dialog.py   B    trash
ui/dialogs.py        B    question, error and text input boxes
docs/                     plan, rules and tasks; docs/journal/ is the daily record of the work
pyproject.toml            settings of the code style checker
e2e/                      end-to-end tests that use the real program
tests/__init__.py         empty file, needed so the tests are found
tests/test_document.py  test_styles.py  test_markdown.py  test_editor.py  test_history.py
tests/test_database.py  test_database_view.py  test_menu.py  test_page_look.py  test_settings.py    A
tests/test_table.py  test_images.py  test_csv_file.py  test_links.py  test_widgets.py    A
tests/test_store.py  test_page_list.py  test_main_frame.py  test_backup.py  test_export.py  test_notes_file.py    B
tests/test_password.py  test_password_ui.py    -
```

**Rules:** the full list is in [rules.md](rules.md). No `import wx` in `core/`, no SQL in `ui/`. If the other person's file needs a change, ask its owner.

### Appearance: Notion's dark theme

Colors and sizes live only in `ui/theme.py`; nobody writes a color code in their own file. Pixel sizes are written as `px(8)` and grow with the display scale. The program opens with the dark theme.

- **Colors** were read from the color variables of a public Notion page. The font and heading sizes were measured there too. The remaining sizes were matched by eye.
- **Parts drawn by Windows** (menus, title bar, scrollbar): `app.SetAppearance(app.Appearance.Dark)`, before the window is created.

| Place | Background | Text |
|---|---|---|
| Page, top bar, board | `back` | `text`; secondary text `faint` |
| Sidebar | `side`; `side_select` when hovered or selected | `side_text`, `side_text_select` when selected |
| Menus and popup windows | `popup`; selected row `hover` | `text`, section heading `faint` |
| Card | `card`, border `line` | `text` |
| Blue button, checked box | `accent` | white |

## 5. Shared contract

The two parts connect only through what is listed here. Do not change it unless you both agree.

```python
# core/document.py  (written by A)
@dataclass
class Block:
    type: str = "text"      # text h1 h2 h3 bullet number todo toggle quote callout code divider page image table outline
    text: str = ""
    checked: bool = False
    ...                     # A's fields such as indent and color; B does not need to know them
    def extra(self): ...                       # everything except type, text and checked, as one text (JSON)
    def load(type, text, checked, extra): ...  # builds a block from a row: Block.load(...)

class Document:
    def __init__(self, blocks=None): ...   # if empty, one empty text block
    blocks: list[Block]
    def end_typing(self): ...              # when typing pauses; closes the undo step
    ...                                    # the other operations are called only by Editor

# core/store.py  (written by B)
class Store:
    def __init__(self, path): ...
    def pages(self): ...                   # list of (id, parent_id, title, status)
    def add_page(self, parent_id, title): ...
    def rename_page(self, page_id, title): ...
    def move_page(self, page_id, parent_id): ...   # ValueError if moved below itself
    def delete_page(self, page_id): ...
    def load_blocks(self, page_id): ...    # list of Block.load(type, text, checked, extra)
    def save_blocks(self, page_id, blocks): ...
    def find(self, text): ...              # list of (id, title, snippet, edited)
    def trash_page(self, page_id): ...             # Stage 4, together with its subpages
    def restore_page(self, page_id): ...           # Stage 4; goes to the top level if its parent is in the trash
    def close(self): ...

# core/markdown.py  (written by A, Stage 4)
def to_markdown(title, blocks): ...        # returns text
def from_markdown(text): ...               # returns a list of Block

# ui  (B builds the window, A provides the editor)
class Editor(wx.Panel):                    # A
    def __init__(self, parent, on_change): ...
    def show(self, document, title=None): ...    # title: the large name above the page; pages.set_title(title) when it changes
    def undo(self): ...                    # Document.undo + refreshing the screen; called by the menu
    def redo(self): ...
    def set_theme(self, theme): ...        # ui/theme.py: LIGHT or DARK
class Sidebar(wx.Panel):                   # B
    def __init__(self, parent, store, on_open): ...
```

**Flow:** the user types → `Editor` changes the `Document` and calls `on_change()` → `MainFrame` waits 0.8 seconds → `document.end_typing()` and `store.save_blocks(...)`.

**Data file:** in the user's home folder; the path is in the [README](../README.md). Do not put it next to the program; the single-file `.exe` runs from a temporary folder, so notes could be lost. To use another file for testing: `main.py test.db`.

## 6. Working together

| Stage | A: Editor | B: Data and window | After merging |
|---|---|---|---|
| Preparation | Together: repo, virtual environment, contract files | Together | An empty window opens on both computers |
| 0 | Editor experiment | `Store` and its tests | The editor approach is settled |
| 1 | `Document` and the real editor | Window, page tree, autosave | A written note is not lost |
| 2 | Block types, "/" menu | Search, moving pages, error messages | A real note can be kept |
| 3 | Moving, undo | Demo data, README, first `.exe` | **A version that can be handed in** |
| 4 | Markdown, dark theme | Board, trash | The highlights are complete |
| 5 | Together: final test, package, code rehearsal | Together | Hand in |

If time runs short, cut from stage 4 and do not skip stage 5. Do not move on until a stage's tests pass.

### Preparation (together)

```powershell
git clone https://github.com/canergundas/Python-Project.git
cd Python-Project
py -3 -m venv .venv
.venv\Scripts\python -m pip install wxPython==4.4.0
```

- [ ] An empty wxPython window also opens on B's computer

Everyone creates their own files with the signatures in section 5. `Block` is ready.

### Git workflow

- Give branches readable names that say what they are for, such as `automated-tests`. `main` always works.
- With every push, A refreshes the "Last update" section at the top of [part-b-data-and-window.md](part-b-data-and-window.md): what changed, what B should look at, and what B has to do.
- Merge once the stage's tests pass. Before merging, the other person reads the code and explains it in their own words.

## 7. Integration tests

At each stage, **both of you together** do these once the two branches are merged. First, all automated tests:

```powershell
.venv\Scripts\python -m unittest
```

| Stage | Do this | Expected |
|---|---|---|
| 1 | Open a page, write three blocks, wait 2 seconds, close and open the program | The three blocks are there in the same order |
| 1 | Type a letter, switch to another page immediately, come back | The letter is there |
| 1 | Type a letter, close the window immediately, open it again | The letter is there |
| 2 | Write one block of each of 8 types, close and open | Type, check mark and text are the same |
| 2 | Search immediately for a word you just wrote | The page appears in the results |
| 3 | Move a block, undo, close and open | The undone state is saved |
| 3 | Run the `.exe` on a computer without Python, write a note, close and open | It opens and the note is there |
| 4 | Click a card, change its content, go back to the board | The change is saved and the card is in the same column |
| 5 | Go through the demo twice from start to finish | No errors |

**If there is a bug:** first write a test that shows it (if it is in `core/`), then fix it.

## 8. Final stage: handing in and presenting

- [ ] All automated tests and the integration tests of stages 1-4 pass again
- [ ] README: installation, running, features, known limitations
- [ ] A short screen recording of the demo (as a backup)
- [ ] **Role swap:** A explains B's files line by line, and B explains A's

Known limitation: blocks are selected as a whole, but a selection cannot start in the middle of one block and end in the middle of another, because each block is a separate text box. If asked, say so openly.

## 9. What has been verified in this plan?

- **By running it:** the whole `core/` contract was written with temporary code, and all 14 automated tests in the task files passed (Python 3.14). The temporary code is not in the project; you will write your own.
- **From documentation:** that the wxPython components and events mentioned in the plan exist.
- **Part A:** the results of the automated tests and measurements are in the journal ([journal/2026-12-25.md](journal/2026-12-25.md)).
- **Together:** `a/notion-kapsam` and `b/asama-4` were merged in a temporary copy; saving, search, switching pages and the board worked. The missing `extra` column was task 1 of part B.
- **Not yet:** the manual tests in section 7 and the `.exe` package.

## 10. If the team grows

| New person | Work to take over | From |
|---|---|---|
| 3rd | Board and trash | B |
| 4th | Block types and dark theme | A |
| 5th | Search, Markdown, demo and README | A and B |
