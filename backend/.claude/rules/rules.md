# Project rules (for Claude only)

Read this file before writing any code, every time, and follow it on every task in this repo.
Run `make check` before reporting work as done.

1. Keep code simple. Follow the official FastAPI docs and the "Conventions" and "Adding a feature"
   sections of README.md. Use what FastAPI and Pydantic already provide before writing your own.
2. Never add comments to code, including docstrings. The user may comment out unused code
   themselves; leave that as it is.
3. Keep the user's folder layout: `app.py` and `src/{app,config,constant,controller,database,
   helper,logger,middleware,model,repository,routes,service,utils}`.
   Do not add `__init__.py` files.
4. OOP: services and repositories are classes with injected dependencies. Add base classes only
   when two real classes share behaviour. Routes stay plain functions, as in the FastAPI docs.
5. Build feature by feature, and nothing before it is needed.
6. Names are readable; function names start with a verb.
7. Use uv only to install and manage dependencies, and keep `uv.lock` up to date. Run the app
   and tools with plain `python` from the `voicebot` conda env, never `uv run`. Install into
   that env with `make install`.
8. Update README.md when structure or conventions change.
9. Git belongs to the user. Commit, push, merge or switch branches only when the user asks for it
   in that message. Never commit `.env` or any secret.
10. Keep code compact: parameters and arguments stay on one line while they fit in 100 characters.
    Do not add trailing commas to force one item per line. Separate functions, classes and
    distinct steps with blank lines.
11. Whenever a change needs a package install or an `.env` change, say so in the report, with the
    exact command or variable.
