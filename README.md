# KSB Migration Platform · v0.2.5

Agentic platform that migrates Mendix apps to React + Spring Boot + PostgreSQL.
One project per Mendix app. Agents and skills are Markdown files in `framework/`.
Agents coordinate among themselves; you review the stories and the plan once (stage 6) and are asked otherwise
only when no agent can act.

## 1. Prerequisites

| Needed | Why |
|---|---|
| **Python 3.11+** | runs the platform |
| **Git** | every approval is committed to the project's history |
| **Claude Code, signed in with your company Claude account** | the agents run through it |
| Docker Desktop with WSL integration | integration tests (`*IT`, Testcontainers PostgreSQL) at stage 8, and "Run app in browser"; without Docker those tests are skipped |
| **JDK 21, Maven, Node.js 20+** | needed from the Development board on: the agents compile and test the code they write. In WSL/Ubuntu: `sudo apt install openjdk-21-jdk maven`, Node.js from nodejs.org or NodeSource. A slice stage stops before using any tokens if one is missing. |

### Sign Claude Code in with your company subscription
The platform does **not** use the chat in the Claude desktop app or browser; other programs can't use that session.
It uses **Claude Code**, which is part of your company's Claude plan, signed in with the same account:

1. Install Claude Code: https://code.claude.com/docs/en/setup
   (Windows: use the native installer so `claude.exe` is on your PATH.)
2. In a terminal run `claude`, choose **Claude account with subscription**, and sign in with your company account.
3. Close that terminal. The platform calls `claude -p` in the background with that login.

This mode is for **one person running the platform on their own machine**. Anthropic doesn't allow
offering a claude.ai login to other users of a product, so for a shared team server switch the provider
to **Company API key** (Platform admin → AI provider) with a key from the Claude Console.

## 2. Start

Windows: double-click `start.bat` · macOS/Linux: `./start.sh`

The first run creates a Python environment and installs five small packages. The platform then opens
http://localhost:8765. It listens on this machine only.

Open **Setup check** and press **Test Claude Code**. When it says Claude answered, you're ready.

Want to look around first without using AI? Platform admin → AI provider → **Simulated agents**.

## 3. Migrate an app

1. In Mendix Studio Pro: **File → Export project package** → `.mpk`.
2. **All projects → New project**, upload the `.mpk`. Stage 0 extracts the model immediately (no AI, nothing leaves
   your machine). Approve it.
3. **Analysis and design (stages 1–5)** run on their own: requirements, as-is architecture, target architecture,
   user stories, UI/API design. After each stage the platform's coordinator either continues, settles the agent's
   questions with its own recommendation (logged in `docs/decisions.md`), or sends problems back to the agent.
4. **Checkpoint (stage 6):** review the stories and the slice plan, then **Approve** (or **Request changes**).
   Approving starts building all slices in plan order.
5. **Build, per slice** (Development board):
   - **7 Develop:** before the first slice the platform puts a proven skeleton in `app/` (Spring Boot, Flyway,
     PostgreSQL, Spring Security, problem+json errors, springdoc, Testcontainers; React, Vite, TypeScript, a typed
     API client generated from the contract, Vitest; docker-compose; CI). One slice-developer agent then builds the
     slice's stories end to end: migrations, entities, services, controllers with role checks, contract, pages,
     and a test per acceptance criterion named after the story (`ST-01 AC2: …`). It runs the build and tests itself.
   - **8 Verify (platform, no AI):** all YAML/JSON parses, `mvn verify`, frontend install, API generation,
     `npm run build`, `npm test`, and every story has a test naming it. The frontend install is the strict `npm ci`
     that Docker and CI use, so a lockfile out of sync with `package.json` is caught here. Build failures go to the **build fixer**
     (3 attempts), then back to the slice developer (2 rounds). Report: `migration/reports/verification/<slice>.md`.
   - **9 Review:** against a fixed checklist (acceptance criteria, role and row-level access, the selected security
     controls, Mendix behaviour). Only open critical/high findings in the slice's own code block it; project-wide
     items (CI, scanners, configuration) go to the **project backlog** (`migration/backlog.yaml`) and never block.
     Re-reviews only check the earlier findings.
   You're asked only if the automatic rounds don't solve it; the board shows the reason in one line.
6. **Run app in browser** starts `docker compose up --build` and opens the frontend (http://localhost:3000; dev
   users admin/admin and user/user). If the Docker build fails, the build fixer gets the errors and the platform
   tries again; the output is in `logs/run-app.log`.
7. **Release (stages 10–12):** deployment, data migration and cutover, operations; run them from the Overview.

Change the approval style in **Platform admin → AI provider → Human approval**: one checkpoint (default), fully
automatic, or every stage. **Restart build phase** on the Development board rebuilds the slices from the skeleton
on the approved stories and plan (the old `app/` is archived).

Project files live in `workspace/projects/<id>/`:
`source/` (your .mpk, never read by agents) · `migration/` (model, docs, stories, contract, plan, reviews, reports,
backlog) · `app/` (the generated application, with its own git history).

## 4. How agents run

For each stage the platform builds a prompt from `AGENTS.md`, the stage's agent file and its skills
(plus the project's design-system widget map and security controls where relevant), then runs:

```
claude -p --output-format stream-json --permission-mode dontAsk --model <agent model> --effort medium
       --tools "Read,Glob,Grep,Edit,Write[,Bash]" --allowedTools "Read,Glob,Grep,Edit(<the agent's output folders>)[,build commands]"
       --disallowedTools "WebFetch,WebSearch,Read(migration/.raw-ir/**),Read(source/**)"
       --strict-mcp-config --disable-slash-commands --setting-sources project,local
       --append-system-prompt-file <file>
```

The prompt goes in on stdin. An agent can write only to the folders its Markdown file declares. The slice developer
and the build fixer may also run `mvn`/`npm`/`node`/`java`; **Setup check → Test Claude Code** verifies that your
Claude Code settings allow that. Full agent logs are kept in `workspace/projects/<id>/logs/`.

### When your Claude usage limit is reached
Agents run on your Claude subscription, so its 5-hour and weekly limits apply. When Claude Code stops because of a
limit, the stage is marked as paused by the usage limit (not as an error), and the platform continues by itself
shortly after the reset time Claude reports (or after 30 minutes if none is given). If the platform was restarted
in between, press **Continue**.

### Stalled runs
A watchdog stops an agent run that stays silent for 20 minutes (setting `idle_timeout_minutes`) or runs past the
stage time limit (`stage_timeout_minutes`, 60), and tries once more automatically. The board shows how long the
current step has been running.

### Token usage
**Platform admin → Usage** shows tokens per project (stacked by agent), per agent and per day, with totals for new
input, cache and output, Claude Code's cost estimate at API prices (not billed on a subscription; it shows relative
effort), a table view and a CSV export. Filter by period and project. Every agent call, including the build fixer,
is recorded separately; runs from before v0.2.3 are taken over once from the stage history.

### Keeping token use down
- **Compact model.** Stage 0 writes `migration/ir/` as compact YAML (about 3% of the raw model: defaults, layout and
  pluggable-widget definitions removed; microflows as ordered steps) plus `ir/OVERVIEW.md`, a one-page summary agents
  read first. The full raw model is kept in `migration/.raw-ir/` for tooling; agents can't read it.
- **Lean runs.** Agents don't load your personal Claude Code setup (plugins, MCP servers, skills, hooks) and get only
  the tools they need. Older Claude Code versions without these flags still work, just without the savings.
- **Models.** Sonnet by default; Opus only for target architecture (3) and code & security review (10). Change it in
  each agent's Markdown (`model:`), or for all agents in Platform admin → AI provider, together with the effort level.
- **Revisions continue the session.** "Request changes" resumes the agent's own session with only your comment,
  instead of redoing the stage from scratch.
- **Visible.** Each stage shows its tokens; the Overview shows the project total. Test Claude Code shows the fixed
  overhead per turn.

### Who may do what
`framework/OWNERSHIP.md` defines it in one place: the owner and co-editors of every artifact (stories, contract,
backend, frontend, tests, …), who may run which commands, the `HANDOFF:` protocol agents use to pass work to the
owner instead of asking you, when a person is asked, and the automatic checks (every YAML/JSON file must parse;
quoting slips are repaired by the platform itself;
platform builds and tests at stage 8). The framework check validates the table.

## 5. Repository layout

| Folder | What it holds |
|---|---|
| `framework/` | agents (stages, cross-cutting, support), 58 skills, security profiles, design-system widget maps |
| `platform/server/` | FastAPI server: projects, orchestrator (stages, gates, slices), agent runner, setup check |
| `platform/web/` | React UI (`dist/` is prebuilt; Node is only needed to change the UI) |
| `platform/packages/` | `mendix_extractor` (.mpk → model), `config_loader` (validates the framework) |
| `evals/` | golden app (Energy Management) |

Validate the framework after editing agents or skills: `python platform/packages/config_loader/loader.py framework`
(Agents & skills → **Reload** picks up changes without restarting.)

Change the UI: `cd platform/web && npm install && npm run dev` (proxies to the running server), then `npm run build`.
After UI changes, check every page renders without errors: `python platform/web/tests/smoke_pages.py http://localhost:8765 <project-id>`.

## 6. Not in v0.2 yet

- Traceability explorer, data migration rehearsal screen and the per-project security dashboard from the design.
- Cross-cutting agents (security, QA, documentation, devops) are listed in each stage's log; their checks are part
  of the reviewer's checklist rather than separate runs.
- Deterministic compilers (XPath → JPA, role matrix) are not written yet; the slice developer does that work, guided
  by the skills.
- Single user: no sign-in, approvals are recorded as "local user".
- The skeleton uses Spring Boot 3.5; moving it to 4.x is a template change in `framework/templates/spring-react/`.
