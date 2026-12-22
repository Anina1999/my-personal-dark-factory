# Decisions

## 2026-12-22: Use uv for Python and packages

**Decision:** Use `uv` instead of `pip` and `venv`.

**Why:** One tool manages the Python version, the packages and the lockfile, so the project installs the same way on every machine.

**Trade-off:** One more tool to install.