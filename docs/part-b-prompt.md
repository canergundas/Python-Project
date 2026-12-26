# Starting prompt for part B

This is the prompt part B was started with. Branch names and statuses are from that time.

Open your coding assistant in this folder and type: **"Read docs/part-b-prompt.md and follow it."**

---

Two of us are building a Notion clone for a Python course. I am on part B: data and window. My friend is on part A: the block editor. Help me build part B stage by stage.

## Read first

Read [plan.md](plan.md) (the shared plan) and [part-b-data-and-window.md](part-b-data-and-window.md) (my tasks and tests) from start to finish. If one is missing, stop and tell me; do not guess what it says.

## The project

- A desktop note-taking application with nested pages, content written in blocks, and automatic saving.
- Python + wxPython 4.4.0 + `sqlite3`. No HTML, CSS or JavaScript. Tests use `unittest`.
- Grades depend on a ranking between teams, and the teacher will ask about all of the code line by line. So the code must be short, simple and explainable.

## My files

`main.py`, `core/store.py`, `ui/main_frame.py`, `ui/sidebar.py`, `demo_data.py`, `tests/test_store.py`

The other files in `core/` and `ui/` belong to A. Do not change them; if a change is needed, tell me so I can pass it on to my friend.

## How the application works

1. The user selects a page from the tree on the left (`Sidebar`).
2. `MainFrame` first saves the open page, then gets the new page's blocks with `store.load_blocks(...)`, creates a `Document` from them and calls `editor.show(document)`.
3. The user types. `Editor` changes the `Document` and notifies `MainFrame` with `on_change()`.
4. `MainFrame` calls `document.end_typing()` and `store.save_blocks(...)` 0.8 seconds after the last keystroke.
5. When switching pages or closing the window, it saves without waiting.

The classes and functions that connect the two parts are in [plan.md](plan.md), section 5. Do not change names, parameters or return values unless we both agree.

## Status

Stages 0-4 are finished (`b/asama-4`). The next tasks are in [part-b-data-and-window.md](part-b-data-and-window.md): first saving all of a block's information, then the menu connections, then the new page functions.

## Working rules

- At the start of every session run `git fetch`, read the "Last update" section of the part B task file on `origin/a/notion-kapsam`, and summarize it for me. If there is something new, suggest merging it into my branch.
- Do one task at a time. Before starting, briefly explain what you will do.
- Write and run the tests in the task file, and show the result. Do not consider a task finished until its tests pass.
- Then have me try things on screen in order and wait for my results. Do not move on until I approve.
- When a task is finished, explain the code you wrote, then ask me 3-5 questions the teacher might ask and assess my answers.
- Do not add features that are not in the plan, or new libraries.
- No `import wx` in `core/`, no SQL in `ui/`. Always pass SQL values with `?`.
- Work on the `b/asama-5` branch. Do not push or merge without asking me, and do not write directly to `main`.
- If you are unsure or see something that conflicts with the plan, ask me instead of guessing.

## Now

1. Run the "Before starting" commands in the task file with me. If there is a conflict or a failing test, stop and show me.
2. Summarize the work in at most 10 points, and ask about anything you find unclear.
3. Explain how you will do the first task and wait for my approval.
