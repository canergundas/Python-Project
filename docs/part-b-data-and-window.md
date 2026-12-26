# Part B: Data and window

## Last update: 26 December 2026

A refreshes this section with every push. Older records are in [journal/](journal/).

**Added and changed**

- **Your `b/asama-5` branch was merged.** `core/store.py` and `tests/test_store.py` were taken as they are. `main_frame.py` and `sidebar.py` conflicted because both branches had rewritten them; our version, which looks like Notion, was kept. All the features you built (Duplicate, favorites, page path, Ctrl+K, back/forward, ordering) exist in this window too and call your `Store` functions
- **Duplicate:** the copy goes directly below the original. `DatabaseStore.copy` copies the database settings and values, because those tables do not belong to `Store`
- **Ordering by dragging:** dropping on the top third of a row uses your `before_id`
- **Sidebar:** database rows no longer appear in the list
- **Page icon, cover, font, full width:** the icon is stored with your `Store.set_icon`, the rest with `core/page_look.py`
- **Light and dark theme**, resizable sidebar; the program remembers the last page and the settings (`core/settings.py`)
- **New blocks:** simple table and image. Images can be pasted and resized from the edge
- **Database:** calendar and gallery views, multi-select, multiple filters and sorts, CSV import and export
- **Row page:** when a database row is opened, its properties appear below its name and can be changed there (`ui/properties.py`). `MainFrame.property_row` finds which database it belongs to
- **Date picker** and a changeable icon for the callout
- **Version history:** an old version is shown with the page's own appearance, not as plain text
- **Daily backup:** the last 7 days, in a backup folder next to the notes file
- **Menus:** our own `ui/menu.py` instead of the Windows menu. Opened with `show_menu(window, rows)`
- **Format bar:** appears above selected text (`ui/format_bar.py`). Letters can be colored
- **Dates:** in the form "5 January 2027"

**What you should look at**

| File | What to look at |
|---|---|
| `ui/main_frame.py`, `ui/sidebar.py` | Your files; you will explain them to the teacher. Start with "How the window works" below |
| `ui/sidebar.py`, `copy_page` | The place that uses `duplicate_page` and `move_page` together |
| `ui/menu.py` | The single class behind all menus |
| `main.py` | The backup is here, before the window opens; unused images are deleted before the window is shown |
| [scope.md](scope.md) | The remaining differences from Notion |
| [roadmap.md](roadmap.md) | What can be done next, in order |

**Your tasks**

- Start new work from the `a/notion-kapsam` branch. Do not make big changes in `main_frame.py` and `sidebar.py`; A maintains their appearance, and they would conflict again
- `Store.is_favorite` and `Store.page_path` are not used in the window (`PageList.favorites` and `PageList.path` do the same from memory). They can stay or be removed

**Not tested:** Mac. The `.exe` package on a computer without Python. The rest of the appearance on Windows (the list is in [part-a-editor.md](part-a-editor.md)). Long use with a real mouse and keyboard.

## How the window works

`MainFrame` is the manager in the middle; the other parts call it, not each other.

1. **Startup:** `Store` is opened, `Sidebar` and the screens on the right are built, and `open_page` opens a page.
2. **Opening a page (`open_page`):** first the old page is saved (`save_now`), then the new page's blocks are read. `current_page_id` changes only once the read succeeds; otherwise the old text would be saved over the new page.
3. **Which screen:** `_show_view` shows one of three screens: `editor`, `database_view`, or `empty` when there are no pages.
4. **Saving:** every change calls `on_editor_change`, which restarts the 0.8-second timer. When the timer runs out, `save_now` runs. If there is an error, the text stays on screen and saving is retried every 2 seconds.
5. **Sidebar:** `PageList` draws the list and passes clicks to `Sidebar`. `Sidebar.change` follows the same order for every operation: save, perform the `Store` operation, report any error, refresh the list.
6. **Back/forward:** opened pages are kept in the `visited` list, and the current position in `place`.

## Decisions

- **Design:** Notion's dark theme. Colors and sizes are in `ui/theme.py`.
- **Desktop, offline, single user.** Full list: [scope.md](scope.md).
- **Text style and color are A's data.** `Store` keeps them in the `extra` column without reading them.
- **The database, version history and links are A's.** They create their own tables; `Store` does not change.

**Your files:** `main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `demo_data.py`, `tests/test_store.py`

## Questions you may be asked in the presentation

- What happens if the program closes while saving?
- Why do you delete the blocks and write them again?
- Why did you use `?` in the SQL queries?
- How are nested pages stored in the table?
- How are subpages copied when a page is duplicated, and what happens if it is interrupted?
- Why does `deleted` take the values 0, 1 and 2?
- How does the search match "ISI" with "ısı"?
- Why is `extra` a single text instead of separate columns? How are old files opened?
