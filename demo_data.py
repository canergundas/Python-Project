"""Makes sample content for the presentation (or N pages for a performance test).

Usage:
    python demo_data.py demo.db
    python demo_data.py --count 100 hundred_pages.db
"""

import argparse
from pathlib import Path

from core.database import Database, DatabaseStore, Property
from core.document import Block
from core.store import Store


def create_demo(path):
    store = Store(str(path))
    try:
        lectures = store.add_page(None, "Lecture Notes")
        store.save_blocks(
            lectures,
            [
                Block("h1", "Fall Semester Courses"),
                Block("text", "All lecture notes and project plans are collected here."),
                Block("bullet", "Python Programming"),
                Block("bullet", "Database Systems"),
                Block("quote", "Short, simple and explainable code is the best code."),
            ],
        )

        project = store.add_page(lectures, "Python Project")
        store.save_blocks(
            project,
            [
                Block("h1", "Notion Clone"),
                Block("h2", "Architecture"),
                Block("number", "core/: business logic and SQLite database"),
                Block("number", "ui/: wxPython window, tree and block editor"),
                Block(
                    "code",
                    "with self.db:\n"
                    "    self.db.execute('DELETE FROM block WHERE page_id = ?', (page_id,))",
                ),
            ],
        )

        tasks = store.add_page(project, "Hand-in List")
        store.save_blocks(
            tasks,
            [
                Block("h2", "Before the Presentation"),
                Block("todo", "Run the automated tests", checked=True),
                Block("todo", "Show the Turkish search test (İstanbul / ISI)", checked=True),
                Block("todo", "Rehearse the code line by line", checked=False),
            ],
        )

        travel = store.add_page(None, "İstanbul Travel Plan")
        store.save_blocks(
            travel,
            [
                Block("h1", "Weekend Route"),
                Block("text", "Entry is 50% off with a museum card."),
                Block("todo", "Check the Bosphorus ferry times", checked=False),
                Block("table", "Stop\tTime\nEminönü\t10.00\nÜsküdar\t13.00", header=True),
                Block("page", "Lecture Notes", page=lectures),
            ],
        )

        homework = store.add_page(None, "Homework")
        data = DatabaseStore(store.db)
        database = Database(
            [
                Property(1, "Status", "select", ["To do", "In progress", "Done"]),
                Property(2, "Due", "date"),
                Property(4, "Tags", "multi_select", ["Python", "Presentation", "Report"]),
                Property(3, "Points", "number"),
            ],
            group=1,
        )
        data.save(homework, database)
        data.add_rows(
            homework,
            [
                (
                    "Project report",
                    {1: "In progress", 2: "2027-01-08", 3: "30", 4: "Python\nReport"},
                ),
                ("Code rehearsal", {1: "To do", 2: "2027-01-11", 4: "Python\nPresentation"}),
                ("Choosing a topic", {1: "Done", 2: "2026-12-24", 3: "10"}),
            ],
        )

        for page_id, icon in ((lectures, "📚"), (project, "🐍"), (travel, "🌉"), (homework, "✅")):
            store.set_icon(page_id, icon)
        store.set_favorite(project, True)
    finally:
        store.close()


def create_many(path, count):
    store = Store(str(path))
    try:
        parents = []
        for i in range(1, count + 1):
            parent_id = parents[(i - 1) % len(parents)] if parents and i % 3 != 1 else None
            pid = store.add_page(parent_id, f"Page {i:03d}")
            store.save_blocks(
                pid,
                [
                    Block("h1", f"Heading {i}"),
                    Block("text", f"Sample line for testing İstanbul, ISI and %50 (#{i})."),
                ],
            )
            if len(parents) < 10:
                parents.append(pid)
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser(description="Makes demo data for Notion Clone")
    parser.add_argument("output", nargs="?", default="demo.db", help="the .db file to create")
    parser.add_argument(
        "--count",
        type=int,
        default=0,
        help="make this many test pages instead of the demo content",
    )
    args = parser.parse_args()

    out = Path(args.output)
    if out.exists():  # a real notes file given by mistake must not be deleted
        parser.error(f"{out} already exists. Delete it first or choose another name.")

    if args.count > 0:
        create_many(out, args.count)
        print(f"{args.count} pages written to {out}")
    else:
        create_demo(out)
        print(f"Demo written to {out}")


if __name__ == "__main__":
    main()
