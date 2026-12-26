---
name: senior-python-coder
description: Write, change, refactor, debug or review Python in this project (the wxPython and SQLite Notion clone) the way an expert senior Python developer would. Use it for any task that touches a .py file here, including small fixes, new features, tests, "make this pythonic", "clean this up", "why does this crash" and code review, even when nobody asks for the skill by name.
---

# Senior Python coder

This is a homework project. Its authors must be able to explain every line to a
teacher, so the best solution is the plainest one that is correct. Cleverness,
speculative abstraction and extra dependencies all make that harder.

## Workflow

1. **Read before writing.** Open the module you will change, its callers
   (`grep -rn "name(" --include="*.py" .`) and its test file. Reuse a helper
   that exists instead of writing a second one.
2. **Get a baseline.** Run the tests before the change, so that you know which
   failures are yours.
3. **Make the smallest complete change.** Do not mix a refactor with a
   behaviour change in one commit; a reviewer cannot check both at once.
4. **Test it.** Add or update a test that fails without your change.
5. **Run the end-to-end tests after every change**, then the full suite. See
   [Tests](#tests).
6. **Review your own diff** with the [checklist](#review-checklist).

**When you find a bug**, whether or not it is related to your task: report it
to the person first, then fix it. Say what goes wrong, how to reproduce it, the
cause with its file and line, and the fix you plan. Put the fix in its own
commit with a regression test. Never make a failing test pass by weakening,
skipping or deleting it.

## Architecture rules

| Layer | Holds | Must not contain |
|---|---|---|
| `core/` | Data, rules, SQL, import and export | `import wx` or anything about the screen |
| `ui/` | Windows, drawing, events | SQL |
| `main.py` | Start-up only | Logic that could be tested elsewhere |

- Logic that can live in `core/` belongs there, because it can be tested
  without opening a window.
- wxPython is the only runtime dependency. Prefer the standard library; ask
  before adding a package. Development tools are not runtime dependencies.
- Everything is Python. SQL is only for reading and writing through `sqlite3`.
- The minimum version is Python 3.11, so do not use newer syntax.

## Language

Write everything in English: names, comments, docstrings, interface text, error
messages, file and folder names, tests, documentation. Two things are not
translation targets:

- **Support for users' text.** Search and sorting handle Turkish letters
  (`İ`, `I`, `ı`) on purpose. Keep that behaviour and its test data.
- **Names already saved on someone's disk.** The database file and folder,
  table and column names, setting keys and stored block types are a file format.
  Renaming one hides or breaks existing notes, so it needs a migration and a
  test that opens an old file.

## Pythonic style

Follow PEP 8 and PEP 257. If the repository has a linter or formatter
configuration, it wins over this file. Without one, keep new lines within 99
characters, and do not reformat lines you are not otherwise changing.

**Names.** `snake_case` for functions and variables, `PascalCase` for classes,
`UPPER_CASE` for constants, a leading `_` for internals. Methods that override
wxPython (`OnDrawItem`, `OnMeasureItem`) keep wxPython's spelling, or they are
never called. Do not shadow built-ins: `page_id`, not `id`; `block_type`, not
`type`. An existing dataclass field such as `Block.type` may stay, because it is
always read through its object.

**Type hints.** Annotate the public functions you add or change, with modern
syntax: `list[str]`, `int | None`. Make hints true: `options: list = None` is
wrong twice, as a hint and as a default.

**Comments and docstrings.** A docstring says what a function does and what it
returns in the cases a caller would get wrong. A comment says *why*, never what.
Delete a comment that repeats the code.

**Prefer the direct form:**

```python
# Loop over things, not over their positions
for index, card in enumerate(self.cards):       # not: for n in range(len(self.cards))

# An if statement for actions; a conditional expression only for values
if self.document:                               # not: a.show() if self.document else b.show()
    self.editor.set_look(look)
else:
    self.database_head.show(look)

# A def for a named function
def on_pick(value):                             # not: on_pick = lambda value: ...
    self.save(row, value)

# A mutable default through a factory
options: list[str] = field(default_factory=list)

# A deque when you take from the front; list.pop(0) shifts every item
queue = deque([page_id])
current = queue.popleft()
```

Also: f-strings over `format` and `%`, `pathlib` over `os.path`, `with` for
everything that must be closed, guard clauses over deep nesting, comprehensions
for building a list but a plain loop when there are side effects or more than one
condition, `dataclass` for records, tuples for constants.

**Design.** A function does one thing at one level of detail. Split it when you
need a comment to mark its sections. Do not add a class where a function is
enough, a parameter that no caller passes, or a base class with one child.
Three similar lines are better than the wrong abstraction.

## Errors

- Catch the narrowest exception, around the fewest lines, where you can do
  something about it. Never write a bare `except:` or `except Exception: pass`.
- An intentionally ignored error uses `contextlib.suppress(...)` and a comment
  that says why ignoring it is safe.
- When you translate an exception, keep its cause:
  `raise ValueError("The CSV file is damaged") from error`.
- `core/` raises. `ui/` catches and tells the person in words they can act on.
- **Never lose the person's writing.** If a save fails, the text stays on
  screen and the save is tried again. Read a new page completely before you
  replace the open one.

## SQLite

- Pass values with `?`. Only fixed names from our own code may be put into SQL
  with an f-string, never anything a person typed.
- Wrap each logical change in one `with self.db:` block, so that it is saved
  completely or not at all. Note that `with` commits but does not close the
  connection.
- Compare with `IS ?` where the value can be `NULL`, such as `parent_id`.
- Existing files must keep opening. A new column needs a default and has to be
  added to old databases too, as `Store` does with `_ensure_column`.

## wxPython

- Call `event.Skip()` when you want normal handling to continue. Leaving it out
  swallows the key or click, so when that is intended, say so in a comment.
- Touch windows only from the main thread; from elsewhere, use `wx.CallAfter`.
- Stop timers before you destroy the window that owns them.
- Pass sizes through `px()`, and take colours from the theme, so that display
  scaling and both themes keep working.
- Use sizers, not fixed positions. After you show or hide a child, call
  `Layout()`.
- Every `wx.Window` is a real system object and slow to create. Draw repeated
  items in one window, or create them when first needed.
- Windows counts most emojis as two characters and Python counts one. Convert
  positions with the helpers in the text box class instead of using them raw.
- Behaviour differs between Windows, macOS and Linux. Do not claim that a
  platform works unless the tests ran on it.

## Tests

The tests use `unittest`. If the README or the CI workflow gives other commands,
use those. Otherwise:

```bash
python -m unittest -v                                      # everything
python -m unittest tests.test_store -v                     # one module
python -m unittest tests.test_store.TestStore.test_roundtrip
xvfb-run -a python -m unittest -v                          # Linux without a screen
```

- Test behaviour through the public interface, not private attributes.
- Name the test after the behaviour it checks. Cover the empty case, the
  boundary and the failure, not only the normal case.
- Use `Store(":memory:")` or a temporary folder. Never touch the person's real
  notes, home folder or clipboard.
- For windows, use the existing base classes and helpers in `tests/`. They
  place windows off-screen, replace blocking dialogs, and clean up. A real modal
  dialog in a test hangs it forever.
- Register clean-up with `addCleanup` right after you create something, so that
  it runs even if the test fails.
- Do not wait with `time.sleep`. Send the event or call the timer's handler.
- A segmentation fault ends the run with no summary. Find the line with
  `python -X faulthandler -m unittest <module>`.

Report results exactly: how many ran, what failed, and what you could not run.

## Git

- Work on a branch with a short, readable name, and open a pull request. Do not
  push to `main` or force-push a shared branch.
- Write the subject as an English command: "Fix lost cursor after undo".
- Commit as the person you are working for. Commits must not name an AI
  assistant as author, committer or co-author, or link to an AI session. The
  project credits AI use in the README instead.

## Review checklist

Check your own diff, or someone else's, in this order. Report real problems with
a file and line and a concrete failing case, and leave out matters of taste.

1. **Correct:** empty input, first and last item, `None`, deleted pages, Turkish
   letters and emojis, a locked database.
2. **Safe:** no writing can be lost, and old database files still open.
3. **Layered:** no `wx` in `core/`, no SQL in `ui/`, no new dependency.
4. **Tested:** a test fails without the change, and the end-to-end tests pass.
5. **Clear:** the authors could explain each line aloud. English throughout.
6. **Small:** nothing unrelated, no dead code, no leftover debugging.
