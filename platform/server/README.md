# server

FastAPI app (`ksbmp/`), single process in v0.1:

| Module | Role |
|---|---|
| `app.py` | HTTP API + serves the built web UI |
| `orchestrator.py` | stage runs, human gates, revision rounds, slice build loop, auto-advance |
| `runner.py` | builds prompts from AGENTS.md + agent + skills; runs Claude Code (`claude_code`, `api_key`) or `mock` |
| `projects.py` | workspaces, safe .mpk unpacking, stage 0 extraction, file access |
| `framework.py` | loads agents, skills, profiles, design systems from `framework/` |
| `setup_check.py` | tool checks and the Claude Code test |
| `db.py` | SQLite state in `workspace/platform.db` |
