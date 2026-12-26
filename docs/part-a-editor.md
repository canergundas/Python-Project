# Part A: Editor

Read [plan.md](plan.md) first; it holds the contract and the shared tests.

**Status:** the code is finished and the automated tests pass ([journal/2026-12-25.md](journal/2026-12-25.md)). The items below remain.

**Files:** `core/document.py`, `core/markdown.py`, `ui/editor.py`, `ui/block_row.py`, `ui/slash_menu.py`, `ui/theme.py`, `tests/test_document.py`, `tests/test_markdown.py`, `tests/test_editor.py`

```powershell
.venv\Scripts\python -m ui.editor
.venv\Scripts\python -m unittest
```

## Remaining work

- [ ] Testing the editor by hand with the keyboard and mouse (list below)
- [ ] Integration tests with B: [plan.md](plan.md), section 7
- [ ] Being able to explain every A file line by line

## Suggested extra features (B → A, for review and a joint decision)

- [ ] **Export the whole workspace to a Markdown folder** (B prepared `core/export.py` and `tests/test_export.py`; it can be connected to the `ui/page_menu.py` menu with `wx.DirDialog` + `export_all(self.store, folder)`)
- [ ] **Syntax highlighting in the code block** (no external library, using Python's `tokenize` module)
- [ ] **Automatic calculation below the table** (`Sum`, `Average`, `Count`, `Empty`)
- [ ] **Find in page** (`Ctrl+F` highlights matches on the open page, with `Next / Previous`)
- [ ] **Page templates** (`duplicate_page` is ready; one-click copy of a page marked as a "template")
- [ ] **Locking a page** (read-only mode; `page_look` + the `⋯` menu)
- [ ] *(Bonus)* **Formula column in databases** (a safe Python `ast` calculator without `eval`)

## To check on Windows

Tested on Windows 10 (125%): the title bar, web address color, icons, selection in menus, image resizing, dragging in the calendar, the date picker and Ctrl+Z in tables all work. What remains:

- [x] Color emoji (light and dark theme) and a clean exit
- [x] 125% display scaling
- [x] No scroll arrow on a short page, a dark scrollbar on a long page
- [ ] The new emoji size at 125%: tested in Wine, not on Windows
- [ ] 150% display scaling: only tested in Wine
- [ ] Extra space was seen below a single-line code block; the cause is being investigated
- [ ] Database views, the row page and Ctrl+K in the light theme
- [ ] Typing `@ # { €` with AltGr on a real keyboard in a table
- [ ] Pasting a real screenshot with Ctrl+V
- [ ] Rounded menu corners and shadow on Windows 11

## Manual test

| Do this | Expected |
|---|---|
| Write a 10-line note without touching the mouse | The cursor never disappears |
| Type "/head" on an empty line, press Enter | The block becomes a heading |
| Choose from the "/" menu with the mouse | The type changes and you can keep typing |
| Drag a block by its handle (⋮⋮) | A blue line shows the position and the block goes there |
| Drag a block to the bottom edge of a long page | The page scrolls |
| Paste multi-line text from another program | Each line becomes a separate block |
| Esc, Shift+Down, Ctrl+C, then Ctrl+V | The selected blocks are copied exactly |
| Click the handle (⋮⋮) | The menu with type, color, duplicate and delete opens |
| Close a toggle list with its arrow | The blocks below it are hidden |
| Select text and press Ctrl+B, then type `**bold**` | Both become bold and the marks are removed |
| Click a web address in the text | It opens in the browser |
| Type `@ # { €` with AltGr | The characters appear and the block does not change |

## Questions you may be asked in the presentation

- Which functions run, in order, when Enter is pressed? (`on_key` → `split` → `apply` → `sync` → `focus`)
- How does `sync` find which rows changed?
- What does undo keep in memory, and why do you make copies?
- Why is the block logic separate from the interface?
- When does the Up arrow move to the previous block, and how do you detect that?
- Why are nested blocks a flat list with indents instead of a tree? How are a block's children found?
- How are bold and italic kept in memory? What happens when a block is split in two?
- What do the random tests check, and why are handwritten tests not enough?
- Why do you have your own `TextBox` class instead of a ready-made growing box?
