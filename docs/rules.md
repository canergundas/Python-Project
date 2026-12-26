# Rules

Read this file and [communication.md](communication.md) before starting any work session.

1. **Everything that can be done in Python is done in Python.** No HTML, CSS, JavaScript or shell scripts. Configuration files that a tool requires, such as the CI workflow, are fine. SQL is only for reading and writing data through `sqlite3`; calculations, text and JSON are handled in Python.
2. wxPython is the application's only external library. Tests use `unittest`, packaging uses PyInstaller. Development tools must not be needed to run the application.
3. No `import wx` in `core/`, no SQL in `ui/`. SQL values are always passed with `?`.
4. Keep the code short, simple and explainable line by line.
5. Everything in the repository is in English: names, comments, docstrings, interface text and documents. The exceptions are the features and tests that handle Turkish text in users' notes.
6. Code follows PEP 8 and Python conventions, and does not reuse built-in names such as `id` or `type` for variables.
7. Work on a branch with a readable name. Nothing is pushed unless the tests pass. Never commit directly to `main` and never force-push it.
8. Everyone commits under their own name, without co-author lines for AI tools. The use of AI is explained in the README.
9. Task files only list the work to be done, without long explanations.
