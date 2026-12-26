# What does Notion have, and what do we do?

Source: the Notion help center, reviewed in a browser on 25 December 2026 (the pages are listed at the end).

**Selection criterion:** features that can work on one person's computer, offline, in pure Python, and that can be explained line by line in the presentation. Status: ✔ ready, ✘ will not be done.

## Section 1: Block types and nesting (A)

| Feature in Notion | Ours | Status |
|---|---|---|
| Text, heading 1-2, bullet, numbered, to-do, quote, code | Same | ✔ |
| Heading 3, divider, toggle list, callout | Same | ✔ |
| Nested blocks with Tab / Shift+Tab | For every type; child blocks move together | ✔ |
| Line-start shortcuts: `*` `-` `+` `[]` `1.` `#` `##` `###` `>` `"` `---` | Same meaning as in Notion (`>` toggle list, `"` quote) | ✔ |
| Changing type with Ctrl+Shift+0…8 | Same | ✔ |
| Ctrl+Enter: check the box, open/close the toggle list | Same; in a code block it leaves the block | ✔ |

## Section 2: Selecting and editing blocks (A)

| Feature in Notion | Ours | Status |
|---|---|---|
| Selecting a block with Esc, extending with Shift+arrow, Shift+click | Same | ✔ |
| Deleting, duplicating (Ctrl+D), moving and indenting selected blocks | Same | ✔ |
| Copy / cut / paste | Blocks are copied as Markdown; a multi-line paste becomes separate blocks | ✔ |
| ⋮⋮ menu: turn into, color, duplicate, delete | Same | ✔ |
| Block color and background | Same color names | ✔ |
| Word and character count of the selection | In the ⋮⋮ menu | ✔ |
| Selecting part of the text across blocks | Not available, because each block is a separate text box | ✘ |

## Section 3: Text style (A)

| Feature in Notion | Ours | Status |
|---|---|---|
| Bold, italic, underline, strikethrough, inline code | Ctrl+B / I / U / Shift+S / E | ✔ |
| `**bold**`, `*italic*`, `` `code` ``, `~strikethrough~` while typing | Same | ✔ |
| Clicking a web address | An address in the text opens in the browser | ✔ |
| Inline equations, mentioning people and dates | | ✘ |

Things without a Markdown equivalent are lost on export: underline, color, and indentation outside lists. All of them are kept when copying inside the program.

## Section 4: Pages (B, together after the merge)

| Feature in Notion | Ours | Status |
|---|---|---|
| Nested pages, moving by dragging, search | Same | ✔ |
| Trash, restore | Same | ✔ |
| Favorites, duplicating a page | Same | ✔ |
| Page icon, recent pages remembered after closing, search that shows the matching line | Same | ✔ |
| Backup | One copy a day, the last 7 days (in a backup folder next to the notes file) | ✔ |
| Cover, font, small text, full width, light and dark theme | Same | ✔ |
| Quick switching (Ctrl+K), back/forward, parent page path | Same | ✔ |
| Page links with `[[` and backlinks | Same | ✔ |
| Page passwords (app lock) | Opt-in password per page; also locks subpages | ✔ |
| Markdown import/export | In the "⋯" menu | ✔ |
| Version history | The last 100 versions, no time limit | ✔ |

## Section 5: Database

| Feature in Notion | Ours | Status |
|---|---|---|
| Board view | Subpages become cards | ✔ |
| Table and list view | Other views of the same records | ✔ |
| Calendar and gallery view | Same | ✔ |
| Properties: text, number, select, date, checkbox | These five | ✔ |
| Multi-select | Same | ✔ |
| Properties on the row page, date picker | Same | ✔ |
| Filter, sort, group | Same | ✔ |
| Multiple filters and sorts | All must match ("and"); there is no "or" | ✔ |
| CSV import and export | In the "⋯" menu | ✔ |
| Relation, rollup, formula, timeline, chart | | ✘ |

## Section 6: Extra blocks (if there is time)

Table of contents in the `/` menu ✔. Simple table and image (from a file or the clipboard) ✔.

## Remaining differences

- View settings (filter, sort) are shared by all views; in Notion each view has its own.
- The position and width of table columns are not saved, and there is no totals row at the bottom.
- Property and row changes cannot be undone with Ctrl+Z.
- A row opens as a full page, not in a side panel.
- There are no styles such as bold and italic in the cells of a simple table.
- Very large simple tables (above roughly 200 cells) become slow.

## Will not be done

| Feature | Why |
|---|---|
| Collaborative editing, comments, sharing, permissions, notifications | Needs a server and user accounts |
| Artificial intelligence, agents, meeting notes, publishing to the web | Needs an internet service |
| Embedding video, audio, PDF and web pages | Heavy and platform-dependent in wxPython |
| Side-by-side columns | Turns the flat block list into a tree and makes the whole editor harder |
| Synced blocks, equations, template buttons | Rarely used, hard to explain |

## Pages reviewed

Under `notion.com/help/`: writing-and-editing-basics, keyboard-shortcuts, what-is-a-block, customize-and-style-your-content, columns-headings-and-dividers, navigate-with-the-sidebar, create-your-first-page, intro-to-databases, views-filters-and-sorts, database-properties, boards, tables, calendars, lists, galleries, timelines, relations-and-rollups, database-templates, duplicate-delete-and-restore-content, search, create-links-and-backlinks, export-your-content, import-data-into-notion, synced-blocks, images-files-and-media, comments-mentions-and-reminders, math-equations, code-blocks.
