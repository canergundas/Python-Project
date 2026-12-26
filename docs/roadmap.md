# Roadmap

What can be added now that the clone is complete? Items are ordered by their impact on the presentation and by size. Each one is small enough to finish in a single session.

**What sets us apart:** when Notion works offline, it downloads only the first 50 rows of a database and does not fetch subpages automatically ([Notion help](https://www.notion.com/help/guides/working-offline-in-notion-everything-you-need-to-know)). In our application everything is on the computer, in a single file. This is the point to highlight in the presentation.

## 1. Before handing in

| Task | Why | Where |
|---|---|---|
| Manual test on Windows | Tested with a script, but not with a real mouse and keyboard; the remaining checks are listed in [part-a-editor.md](part-a-editor.md) | every screen |
| Opening the `.exe` on a computer without Python | Only tested by hiding Python | README, Packaging |

## 2. Small tasks, big impact

| Task | How |
|---|---|
| Sum, average and count below the table | One function in `core/database.py`, one row below `ui/table.py` |
| Duplicating a row and hiding a column | The row menu and one field in `Property` |
| Locking a page | The read-only editor is ready; one field in the `page_look` table and one item in the "⋯" menu |
| Templates | Duplicating a page marked as a "template"; `duplicate_page` is ready |
| Find in page | Ctrl+F currently searches all pages |
| Today page | Opens the page named after the date, or creates it if it does not exist |

## 3. Medium-sized tasks

| Task | Watch out for |
|---|---|
| Making long pages faster | Each block is several Windows windows. First the handles should be drawn instead of being windows; if that is not enough, only the visible rows should be built |
| Relation property (linking two databases) | Page ids are stored as the value; rollups are built on top of this |
| Formula | `eval` is not used, because it would run what the user types as a program. A small calculator built on the `ast` module is enough for the four operations |
| Colored text in the code block | The standard `tokenize` module is enough for Python |
| Exporting all notes as a Markdown folder | `core/export.py` is ready; it needs to be connected to the menu |

## 4. Long term

- **Syncing between two computers:** putting an open database file in a folder such as OneDrive can corrupt it. The safe way is to sync page by page, using each page's edit time.
- **Web version:** `core/` can be used as it is because it knows nothing about the interface; `ui/` would be rewritten.

## Do not do

- **Moving the search to SQLite FTS5:** this was tried. The current search scans 40,000 blocks in 0.1 seconds. With FTS5, typing "ISI" does not find "ısı".
- **Collaborative editing and artificial intelligence:** these need a server, accounts and the internet, and would undo the project's advantages of being offline and explainable.
