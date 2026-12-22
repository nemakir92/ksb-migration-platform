"""Agent runner: turns an agent definition into a Claude Code run.

Providers:
  claude_code  runs your local `claude` CLI, signed in with your own (company) Claude account.
  api_key      runs `claude --bare` with ANTHROPIC_API_KEY (for shared servers).
  mock         writes placeholder outputs, no LLM (for trying the platform and for tests).

Security: the prompt is passed on stdin and the system prompt through a file, so no
model-facing text is ever placed on a command line. Writes are limited with
permission rules to the agent's declared output paths.
"""
import json
import threading
import re
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import db, framework
from .config import FRAMEWORK_DIR
from .projects import map_path, project_dir

BUILD_STAGES = {7}  # agent stages that may run build and test commands (the slice developer)
TOOLCHAIN = {7: ["java", "mvn", "node", "npm"], 8: ["java", "mvn", "node", "npm"]}
TOOL_HELP = {"java": "JDK 21 (sudo apt install openjdk-21-jdk)", "mvn": "Maven (sudo apt install maven)",
             "node": "Node.js 20+ (nodejs.org or NodeSource)", "npm": "npm (comes with Node.js)"}
BUILD_HINT = """
Building and testing: after your stage, the platform itself installs dependencies, builds and tests the app
(Maven; npm install/ci, the API generation script, build and test) and sends you any errors to fix.
- Declare every dependency in pom.xml / package.json; you cannot install anything yourself.
- In package.json, make "build" work from a clean checkout: put API type generation in a "prebuild" script.
- You may try a build yourself, as single commands from the project root, without `cd ... &&`, e.g.
  `mvn -q -f app/backend/pom.xml compile` or `npm --prefix app/frontend run build`.
- If you could not build or test, that alone is NOT a reason for STATUS: ATTENTION. Finish your work, say in your
  summary what you couldn't verify, and report STATUS: OK. The platform build is the check.
"""


def missing_tools(stage, pdir):
    """Build tools a stage needs that are not installed, checked before any tokens are spent."""
    need = TOOLCHAIN.get(int(stage), [])
    out = []
    for t in need:
        if t == "mvn" and (Path(pdir) / "app" / "backend" / ("mvnw.cmd" if os.name == "nt" else "mvnw")).exists():
            continue  # the Maven wrapper downloads Maven itself
        if not shutil.which(t):
            out.append(t)
    return out
BUILD_COMMANDS = ["Bash(java -version)", "Bash(node --version)", "Bash(mvn *)", "Bash(./mvnw *)", "Bash(mvnw *)", "Bash(npm *)", "Bash(npx *)",
                  "Bash(node *)", "Bash(java *)", "Bash(gradle *)", "Bash(./gradlew *)"]

PLANNER_FORMAT = """
Write plan/slices.yaml in exactly this shape (YAML):
slices:
  - id: F-0
    title: Foundation (skeleton, sign-in, base schema, CI)
    stories: []
    depends_on: []
  - id: S-1
    title: <short title>
    stories: [EM-STORY-001, EM-STORY-002]
    depends_on: [F-0]
"""

READING_RULES = """
Reading the model efficiently (it is large, and every file you open costs time and budget):
- Start with migration/ir/OVERVIEW.md: it lists every entity, attribute, association, microflow, page and role.
- Open a unit file (migration/ir/<kind>/<Module>.<Name>.yaml) only when you need its detail. Use Grep to find
  which units mention something before opening files. Never read whole folders.
- Do not read the same file twice. Do not read migration/.raw-ir/ or source/.
"""

QUESTION_RULES = """
Questions for people (they cost the approver time, so ask only what the evidence cannot settle):
- First try to answer it yourself from the Mendix model: Grep the units, check where something is used, read the
  security rules. If the model shows the answer (e.g. whether an association or page is still used), decide it,
  and record it under an "Assumptions" heading in your output with the IR units as evidence. Do not ask.
- Ask only business, policy or infrastructure facts that are not in the model (e.g. production instance count,
  upload limits, retention). At most 5 questions per run.
- Every question MUST carry your recommended answer, so the person can accept it with one click. One line each:
  QUESTION: <question> || RECOMMEND: <the answer you would choose, written as a decision> || OPTIONS: <alt 1> ; <alt 2> || WHY: <one sentence, with IR units as evidence>
- Keep working with your recommendation as the assumption; mark it "inferred" in your outputs.
"""

STATUS_RULES = """
Report honestly how this stage went. The platform continues to the next stage without a person when you report OK,
so only report OK when it is true. End your reply with exactly one of these lines:
STATUS: OK
STATUS: ATTENTION: <one sentence: what a person must look at>
Report ATTENTION only when a person must act: something the machine lacks, or a business fact that is in neither
the model nor docs/decisions.md and has no sensible default.
Work that belongs to another agent is a handoff, not ATTENTION (owners: framework/OWNERSHIP.md). One line each:
HANDOFF: <database|backend|contract|frontend|review|tests|requirements|architecture|stories|design|plan>: <what must change and why>
"""

DELEGATED = ("Delegated to the agents: use the recommendation if one was given; otherwise choose what the Mendix "
             "model supports best, keep today's behaviour where unsure, and record the choice as an assumption.")

STORY_FORMAT = """
Write one file per story: stories/<STORY-ID>.yaml with keys: id, title, epic, as_a, acceptance (list),
source (list of IR unit references), inferred (true/false).
"""


def find_claude():
    """Prefer a native executable; on Windows avoid the npm .cmd shim (it runs through cmd.exe)."""
    home = Path.home()
    native = [home / ".local/bin/claude.exe", home / ".local/bin/claude", home / ".claude/local/claude"]
    if os.name == "nt":
        p = shutil.which("claude.exe")
        if p:
            return p
        for cand in native:
            if cand.exists() and cand.suffix == ".exe":
                return str(cand)
    p = shutil.which("claude")
    if p:
        return p
    for cand in native:
        if cand.exists():
            return str(cand)
    return None


_FLAGS = None


def supported_flags(claude):
    """Flags this Claude Code version knows, so older installs still run (only without the savings)."""
    global _FLAGS
    if _FLAGS is None:
        try:
            h = subprocess.run([claude, "--help"], capture_output=True, text=True, timeout=30).stdout
        except Exception:  # noqa: BLE001
            h = ""
        _FLAGS = {f for f in ("--tools", "--strict-mcp-config", "--disable-slash-commands", "--setting-sources",
                              "--exclude-dynamic-system-prompt-sections", "--effort") if f in h}
    return _FLAGS


def lean_flags(claude, tools, effort=None):
    """Load only what an agent needs. Without these, every run also carries your personal Claude Code
    setup (plugins, MCP servers, skills, hooks, all built-in tools), and that is re-sent on every turn."""
    have = supported_flags(claude)
    f = []
    if "--tools" in have:
        f += ["--tools", tools]
    if "--strict-mcp-config" in have:
        f += ["--strict-mcp-config"]  # no MCP servers
    if "--disable-slash-commands" in have:
        f += ["--disable-slash-commands"]  # no skills or commands from your setup
    if "--setting-sources" in have:
        f += ["--setting-sources", "project,local"]  # skip ~/.claude settings: plugins, hooks
    if "--exclude-dynamic-system-prompt-sections" in have:
        f += ["--exclude-dynamic-system-prompt-sections"]  # better prompt-cache reuse between runs
    if effort and "--effort" in have:
        f += ["--effort", effort]
    return f


def _usage(result):
    u = (result or {}).get("usage") or {}
    return {"in": (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
            "cached": u.get("cache_read_input_tokens") or 0,
            "out": u.get("output_tokens") or 0}


def _skill_text(sid):
    s = framework.load()["skills"].get(sid)
    if not s:
        return ""
    out = f"\n## Skill: {sid}\n{s['_body']}\n"
    if s.get("_rules"):
        out += f"\n### rules.yaml\n```yaml\n{s['_rules']}\n```\n"
    return out


def build_system_prompt(project, agent, scope, extra_skills=()):
    f = framework.load()
    parts = [
        "# Platform context",
        f"You are an agent in the KSB Migration Platform, migrating the Mendix app '{project['name']}' "
        f"(Mendix {project.get('mendix_version') or 'unknown'}) to React + Spring Boot + PostgreSQL.",
        "Project layout (relative to the working directory):",
        "- migration/ : extracted model (ir/), docs/, stories/, contracts/, design/, plan/, reviews/, reports/",
        "- app/ : the generated application (backend/, frontend/, db/, ci/, deploy/)",
        "Paths in your agent definition are relative: docs/x means migration/docs/x; backend/x means app/backend/x.",
        f"Selected design system: {project.get('design_system')}. Security profiles: {project.get('security_profiles')}.",
        f"Scope of this run: {scope}.",
        "",
        f["agents_md"],
        "",
        "# Your agent definition",
        agent["_body"],
        "",
        "# Your skills",
    ]
    for sid in list(agent.get("skills") or []) + list(extra_skills):
        parts.append(_skill_text(sid))
    if int(agent.get("stage", -1)) in (5, 7):
        ds = f["design_systems"].get(project.get("design_system") or "", {})
        if ds:
            parts.append(f"\n# Design system widget map\n```yaml\n{ds['widget_map']}\n```")
    if int(agent.get("stage", -1)) in (1, 3, 4, 7, 9):
        for pid in (project.get("security_profiles") or "").split(","):
            base = pid.split("-L")[0]
            prof = f["profiles"].get(base)
            if prof and prof.get("_controls", "").strip() not in ("", "[]"):
                parts.append(f"\n# Security controls: {base}\n```yaml\n{prof['_controls']}\n```")
    return "\n".join(parts)


def build_user_prompt(project, agent, scope, revision_comment, answered):
    inputs = [map_path(p) for p in agent.get("inputs") or []]
    outputs = [map_path(p) for p in agent.get("outputs") or []]
    lines = [
        f"Run stage {agent['stage']}: {agent['title']}.",
        f"Read your inputs from: {', '.join(inputs)}." if inputs else "",
        f"Write your outputs to: {', '.join(outputs)}.",
        "Follow your procedure and rules. Keep trace links to IR units in everything you write.",
        READING_RULES if any("ir/" in i for i in inputs) else "",
    ]
    if scope != "project":
        lines.append(f"This run is for slice {scope} only: read migration/plan/slices.yaml for its stories. "
                     "Read only those stories and the model units they reference; ignore the rest of the app.")
    if int(agent["stage"]) == 4:
        lines.append(STORY_FORMAT)
    if int(agent["stage"]) == 9 and scope != "project":
        prev = project_dir(project["id"]) / "migration" / "reviews" / f"{scope}-findings.yaml"
        lines.append(f"Write your findings to migration/reviews/{scope}-findings.yaml and the summary to migration/reviews/{scope}.md."
                     + (" This is a RE-REVIEW: the file already exists. Check each open finding, set status resolved or open, "
                        "and add new findings only for critical/high problems in code changed since." if prev.exists() else ""))
    if int(agent["stage"]) == 7 and scope != "project":
        lines.append(f"Write the coverage report to migration/reports/tests/{scope}.md.")
    if int(agent["stage"]) == 6:
        lines.append(PLANNER_FORMAT)
    if answered:
        lines.append("Answers to earlier questions (treat as decisions):")
        lines += [f"- Q: {a['text']}\n  A: {a['answer']}" for a in answered]
    if revision_comment:
        lines.append(f"\nREVISION REQUESTED by the approver. Address this and update your outputs:\n{revision_comment}")
    lines.append(QUESTION_RULES)
    if int(agent.get("stage", -1)) in BUILD_STAGES:
        lines.append(BUILD_HINT)
    lines.append(STATUS_RULES)
    lines.append("\nWhen finished, reply with a short summary of what you wrote, then your QUESTION lines (if any).")
    return "\n".join(l for l in lines if l)


def _abs_rule(pdir, rel):
    """Absolute form for a permission rule: //home/me/x on Linux/WSL/macOS, //c/Users/me/x on Windows."""
    p = (Path(pdir).resolve() / rel).as_posix()
    if len(p) > 1 and p[1] == ":":  # C:/Users -> /c/Users
        p = "/" + p[0].lower() + p[2:]
    return "/" + p if p.startswith("/") else "//" + p


def write_patterns(agent):
    """Folders/files the agent may write: its declared write permissions plus every output it is told to produce."""
    out = []
    declared = list(agent.get("permissions", {}).get("write") or []) + list(agent.get("outputs") or [])
    for p in dict.fromkeys(declared):
        m = map_path(p).rstrip("/")
        if "*" not in m and "." not in m.split("/")[-1]:
            m += "/**"  # a folder
        out.append(m)
    return list(dict.fromkeys(out))


def allowed_tools(agent, pdir=None):
    rules = ["Read", "Glob", "Grep"]
    for m in write_patterns(agent):
        # Each path twice: anchored at the working directory (/x) and absolute (//abs/x), so the rule matches
        # however Claude Code resolves the file path (symlinks, WSL, Windows drive letters).
        rules.append(f"Edit(/{m})")
        if pdir is not None:
            rules.append(f"Edit({_abs_rule(pdir, m)})")
    if int(agent.get("stage", -1)) in BUILD_STAGES:
        rules += BUILD_COMMANDS
    return rules


def _prepare_output_dirs(pdir, agent):
    for m in write_patterns(agent):
        base = m.split("*")[0].rstrip("/")
        d = Path(pdir) / base
        if "." in d.name and "*" not in m:
            d = d.parent  # a file: create its folder
        d.mkdir(parents=True, exist_ok=True)


def run_agent(project, agent, scope, revision_comment, log, run_id, resume_session=None):
    settings = db.get_settings()
    provider = settings.get("provider", "claude_code")
    answered = db.q("SELECT text, answer FROM questions WHERE project_id=? AND status='answered'", project["id"])
    pdir = project_dir(project["id"])
    if provider == "mock":
        return _run_mock(pdir, agent, scope, log)

    claude = find_claude()
    if not claude:
        raise RuntimeError("Claude Code CLI not found. Install it and sign in: see Setup check.")
    sys_file = pdir / "logs" / f"run-{run_id}-system.md"
    sys_file.write_text(build_system_prompt(project, agent, scope), encoding="utf-8")
    prompt = build_user_prompt(project, agent, scope, revision_comment, answered)
    (pdir / "logs" / f"run-{run_id}-prompt.md").write_text(prompt, encoding="utf-8")

    model = settings.get("model_override") or agent.get("model") or "sonnet"
    build = int(agent.get("stage", -1)) in BUILD_STAGES
    tools = "Read,Glob,Grep,Edit,Write" + (",Bash" if build else "")
    cmd = [claude, "-p", "--output-format", "stream-json", "--verbose",
           "--append-system-prompt-file", str(sys_file),
           "--permission-mode", "dontAsk",
           "--allowedTools", ",".join(allowed_tools(agent, pdir)),
           "--disallowedTools", "WebFetch,WebSearch,Read(migration/.raw-ir/**),Read(source/**)",
           "--model", model] + lean_flags(claude, tools, settings.get("effort"))
    if resume_session and revision_comment:
        # Revision: continue the agent's own session. It already has the model and its outputs in context,
        # so it edits instead of re-reading everything from scratch.
        cmd += ["--resume", resume_session]
        prompt = (f"REVISION REQUESTED by the approver. Update your outputs to address this:\n{revision_comment}\n\n"
                  + (BUILD_HINT + "\n" if build else "")
                  + "Change only what the comment needs. When finished, reply with a short summary of what you changed, "
                  "then any new QUESTION lines in the same format as before (with RECOMMEND, OPTIONS and WHY)"
                  + ", and end with the STATUS line as before.")
        (pdir / "logs" / f"run-{run_id}-prompt.md").write_text(prompt, encoding="utf-8")
    env = _env_for(settings, cmd)  # subscription login unless the API-key provider is chosen

    _prepare_output_dirs(pdir, agent)
    log(f"Starting Claude Code ({provider}, model {model}, effort {settings.get('effort') or 'default'})"
        + (f", continuing session {resume_session}" if "--resume" in cmd else "") + f" in {pdir}")
    log("May write: " + ", ".join(r for r in allowed_tools(agent, pdir) if r.startswith("Edit(")))
    timeout = int(settings.get("stage_timeout_minutes") or 60) * 60
    result, err = _invoke(cmd, prompt, pdir, env, log, timeout)
    if not result and "--resume" in cmd and "session" in err.lower():
        log("Could not continue the earlier session; starting a fresh run with the comment.")
        return run_agent(project, agent, scope, revision_comment, log, run_id, None)
    if not result:
        raise RuntimeError(f"Claude Code ended without a result (exit {proc.returncode}). Check Setup check: is Claude Code signed in?")
    if result.get("is_error") or result.get("subtype") not in (None, "success"):
        raise RuntimeError(f"Claude Code reported an error: {str(result.get('result') or result.get('subtype'))[:500]}")
    denials = result.get("permission_denials") or []
    for d in denials:
        inp = d.get("tool_input") or {}
        log(f"BLOCKED by permissions: {d.get('tool_name')} {inp.get('file_path') or inp.get('command') or inp.get('path') or ''}")
    u = _usage(result)
    log(f"Tokens: {u['in']:,} input, {u['cached']:,} read from cache, {u['out']:,} output")
    from . import usage as _usage_store
    _usage_store.record(project["id"], run_id, agent.get("stage"), scope, agent["id"], model, u, result.get("total_cost_usd"))
    return {"summary": result.get("result") or "", "session_id": result.get("session_id"),
            "cost_usd": result.get("total_cost_usd"), "usage": u, "denials": denials}


class Stalled(RuntimeError):
    """Claude Code produced no output for too long, or ran past the stage time limit; the process was stopped."""


def _invoke(cmd, prompt, pdir, env, log, timeout):
    """Run one Claude Code process; the prompt goes in on stdin. Returns (result event, stderr).

    A watchdog stops the process when it runs past `timeout` or stays silent for the idle limit, so a hung tool or
    network stall can't keep a stage "running" forever. stderr is drained continuously so a full pipe can't block it.
    """
    idle_limit = int(float(db.get_settings().get("idle_timeout_minutes") or 20) * 60)
    proc = subprocess.Popen(cmd, cwd=pdir, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", env=env)
    proc.stdin.write(prompt)
    proc.stdin.close()
    start = time.time()
    state = {"last": start, "why": None}
    err_lines = []

    def drain_err():
        for l in proc.stderr:
            err_lines.append(l)
            state["last"] = time.time()

    def watchdog():
        while proc.poll() is None:
            now = time.time()
            if now - start > timeout:
                state["why"] = f"ran past the stage time limit ({timeout // 60} minutes)"
            elif now - state["last"] > idle_limit:
                state["why"] = f"produced no output for {idle_limit // 60} minutes"
            if state["why"]:
                proc.kill()
                return
            time.sleep(5)

    threading.Thread(target=drain_err, daemon=True).start()
    threading.Thread(target=watchdog, daemon=True).start()
    result = None
    for line in proc.stdout:
        state["last"] = time.time()
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            log(line)
            continue
        _log_event(ev, log)
        if ev.get("type") == "result":
            result = ev
    proc.wait()
    err = "".join(err_lines)
    if err.strip():
        log("stderr: " + err.strip()[:2000])
    if state["why"] and not result:
        raise Stalled(f"Claude Code was stopped: it {state['why']}.")
    return result, err


def _env_for(settings, cmd):
    env = dict(os.environ)
    if settings.get("provider") == "api_key":
        cmd.insert(1, "--bare")
        key = settings.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("Provider api_key selected but no ANTHROPIC_API_KEY is set.")
        env["ANTHROPIC_API_KEY"] = key
    else:
        env.pop("ANTHROPIC_API_KEY", None)
    return env


FIXER_COMMANDS = ["Bash(mvn *)", "Bash(./mvnw *)", "Bash(npm *)", "Bash(npx *)", "Bash(node *)", "Bash(java *)"]


def run_fixer(project, scope, stage, failure, log, run_id, attempt, resume_session=None, kind="build"):
    """Build fixer: gets the failing build output, fixes backend/frontend, runs the build itself until it passes."""
    settings = db.get_settings()
    pdir = project_dir(project["id"])
    claude = find_claude()
    if not claude:
        raise RuntimeError("Claude Code CLI not found.")
    agent = framework.load()["agents"]["build-fixer"]
    sys_file = pdir / "logs" / f"run-{run_id}-fixer-system.md"
    agents_md = (FRAMEWORK_DIR.parent / "AGENTS.md")
    sys_file.write_text((agents_md.read_text(encoding="utf-8") if agents_md.exists() else "") + "\n\n" + agent.get("_body", ""),
                        encoding="utf-8")
    what = {8: "build and tests"}.get(int(stage), "build")
    if kind == "files":
        prompt = (f"After stage {stage} ({scope}) some structured files in the project don't parse. Fix attempt {attempt}.\n\n"
                  f"{failure}\n\nFix only the syntax (quoting, indentation, brackets); keep every value's meaning. "
                  "Reply with a short summary and the STATUS line.")
    else:
        prompt = (f"The platform's {what} for slice {scope} failed after stage {stage}. Fix attempt {attempt}.\n\n"
                  f"Failure:\n{failure}\n\n"
                  "Make it pass as your procedure says, verify by running the build yourself, then reply with a short summary "
                  "and the STATUS line (STATUS: OK when the build passes for you).")
    (pdir / "logs" / f"run-{run_id}-fixer-{attempt}-prompt.md").write_text(prompt, encoding="utf-8")
    rules = ["Read", "Glob", "Grep"]
    for m in write_patterns(agent):  # from build-fixer.md, which matches framework/OWNERSHIP.md
        rules += [f"Edit(/{m})", f"Edit({_abs_rule(pdir, m)})"]
    rules += FIXER_COMMANDS
    model = settings.get("model_override") or agent.get("model") or "sonnet"
    cmd = [claude, "-p", "--output-format", "stream-json", "--verbose", "--append-system-prompt-file", str(sys_file),
           "--permission-mode", "dontAsk", "--allowedTools", ",".join(rules),
           "--disallowedTools", "WebFetch,WebSearch,Read(migration/.raw-ir/**),Read(source/**)",
           "--model", model] + lean_flags(claude, "Read,Glob,Grep,Edit,Write,Bash", settings.get("effort"))
    if resume_session:
        cmd += ["--resume", resume_session]  # keeps what it learned in the previous attempt
    env = _env_for(settings, cmd)
    log(f"Build fixer (attempt {attempt}, model {model}) starting")
    result, _ = _invoke(cmd, prompt, pdir, env, log, int(settings.get("stage_timeout_minutes") or 60) * 60)
    if not result:
        raise RuntimeError("Build fixer ended without a result")
    for d in result.get("permission_denials") or []:
        inp = d.get("tool_input") or {}
        log(f"BLOCKED by permissions: {d.get('tool_name')} {inp.get('file_path') or inp.get('command') or ''}")
    u = _usage(result)
    log(f"Build fixer tokens: {u['in']:,} input, {u['cached']:,} cached, {u['out']:,} output")
    from . import usage as _usage_store
    _usage_store.record(project["id"], run_id or None, stage, scope, "build-fixer", model, u, result.get("total_cost_usd"))
    return {"summary": result.get("result") or "", "session_id": result.get("session_id"), "usage": u}


def _log_event(ev, log):
    t = ev.get("type")
    if t == "system" and ev.get("subtype") == "init":
        log(f"Session {ev.get('session_id')} · model {ev.get('model')}")
    elif t == "assistant":
        for block in (ev.get("message") or {}).get("content") or []:
            if block.get("type") == "text" and block.get("text", "").strip():
                log("Agent: " + block["text"].strip()[:600])
            elif block.get("type") == "tool_use":
                inp = block.get("input") or {}
                target = inp.get("file_path") or inp.get("path") or inp.get("pattern") or inp.get("command") or ""
                log(f"Tool {block.get('name')}: {str(target)[:200]}")
    elif t == "system" and ev.get("subtype") == "api_retry":
        log(f"Retrying API call (attempt {ev.get('attempt')}): {ev.get('error')}")
    elif t == "result":
        log(f"Finished: {ev.get('subtype')} · {ev.get('num_turns')} turns")


def _mock_slice_code(pdir, scope, log):
    """Simulated slice developer: real, compiling code and one test per story, so stage 8 can verify for real."""
    import yaml as _y
    plan = pdir / "migration" / "plan" / "slices.yaml"
    stories = []
    try:
        for s_ in (_y.safe_load(plan.read_text(encoding="utf-8")) or {}).get("slices") or []:
            if str(s_.get("id")) == scope:
                stories = [str(x) for x in s_.get("stories") or []]
    except Exception:  # noqa: BLE001
        pass
    ident = re.sub(r"[^A-Za-z0-9]", "_", scope)
    fe = pdir / "app" / "frontend" / "src" / "slices"
    fe.mkdir(parents=True, exist_ok=True)
    tests = "\n".join(f"  it('{st} AC1: simulated test for {st}', () => expect(slice{ident}.stories).toContain('{st}'))" for st in stories)
    (fe / f"{scope}.ts").write_text(f"export const slice{ident} = {{ id: '{scope}', stories: {stories!r} }}\n", encoding="utf-8")
    (fe / f"{scope}.test.ts").write_text(
        "import { describe, expect, it } from 'vitest'\n"
        f"import {{ slice{ident} }} from './{scope}'\n\n"
        f"describe('{scope}', () => {{\n  it('{scope}: slice module loads', () => expect(slice{ident}.id).toBe('{scope}'))\n"
        + (tests + "\n" if tests else "") + "})\n", encoding="utf-8")
    if os.environ.get("KSBMP_MOCK_BREAK") == scope:  # test aid: code that doesn't compile
        (fe / f"{scope}.ts").write_text(f"export const slice{ident}: number = 'not a number'\n", encoding="utf-8")
    log(f"Mock slice developer: wrote app/frontend/src/slices/{scope}.ts and a test for each of {len(stories)} stories")


def _run_mock(pdir, agent, scope, log):
    """Write plausible placeholder outputs so the whole flow can be tried without an LLM."""
    stage = int(agent["stage"])
    log(f"Mock provider: writing placeholder outputs for stage {stage} ({scope})")
    if stage == 7 and scope != "project":
        _mock_slice_code(pdir, scope, log)
    if stage == 9 and scope != "project":
        rv = pdir / "migration" / "reviews"
        rv.mkdir(parents=True, exist_ok=True)
        bad = os.environ.get("KSBMP_MOCK_FINDING", "")  # e.g. "S-1" adds one blocking finding on the first review
        mark = pdir / "logs" / f"mock-finding-{scope}"
        findings = [{"id": f"{scope}-P1", "severity": "medium", "scope": "project", "status": "open",
                     "title": "Add a dependency scanner to CI", "fix": "OWASP dependency-check in the pipeline"}]
        if bad == scope and not mark.exists():
            mark.write_text("x")
            findings.append({"id": f"{scope}-01", "severity": "high", "scope": "slice", "status": "open",
                             "title": "Endpoint missing role check", "fix": "Add @PreAuthorize for the module roles"})
        elif (rv / f"{scope}-findings.yaml").exists():
            import yaml as _y
            old = (_y.safe_load((rv / f"{scope}-findings.yaml").read_text(encoding="utf-8")) or {}).get("findings") or []
            findings = [{**f, "status": "resolved"} if f.get("scope") == "slice" else f for f in old]
        import yaml as _y
        (rv / f"{scope}-findings.yaml").write_text(_y.safe_dump({"findings": findings}, sort_keys=False), encoding="utf-8")
        (rv / f"{scope}.md").write_text(f"# Review {scope}\n\nSimulated review.\n", encoding="utf-8")
        return {"summary": "Mock review complete.\nSTATUS: OK", "session_id": None, "cost_usd": 0,
                "usage": {"in": 0, "out": 0, "cached": 0}}
    for pat in agent.get("outputs") or []:
        m = map_path(pat)
        if stage == 4 and "stories/" in m:
            for i in range(1, 4):
                f = pdir / f"migration/stories/EM-STORY-00{i}.yaml"
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(f"id: EM-STORY-00{i}\ntitle: Placeholder story {i}\nepic: Measures\nas_a: LocalMaster\n"
                             f"acceptance:\n  - Given ..., when ..., then ...\nsource: [EnergyManagement.Measure]\ninferred: false\n")
            continue
        if stage == 6 and m.endswith("plan/slices.yaml") or (stage == 6 and "plan/" in m):
            f = pdir / "migration/plan/slices.yaml"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("slices:\n  - id: F-0\n    title: Foundation (skeleton, sign-in, base schema, CI)\n    stories: []\n    depends_on: []\n"
                         "  - id: S-1\n    title: Measures\n    stories: [EM-STORY-001, EM-STORY-002]\n    depends_on: [F-0]\n"
                         "  - id: S-2\n    title: Nonconformities\n    stories: [EM-STORY-003]\n    depends_on: [S-1]\n")
            continue
        if "*" in m:
            base = m.split("*")[0].rstrip("/") or "migration"
            ext = Path(m).suffix if Path(m).suffix and "*" not in Path(m).suffix else ".md"
            f = pdir / base / f"{'mock' if scope == 'project' else scope}-output{ext if ext != '.**' else '.md'}"
        else:
            f = pdir / m
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.name == "openapi.yaml":
            text = "openapi: 3.0.3\ninfo: {title: Mock, version: '1'}\npaths:\n  /health:\n    get:\n      responses: {'200': {description: OK}}\n"
        elif f.suffix in (".yaml", ".yml"):
            text = f"# {agent['title']} ({scope}), placeholder written by the mock provider\nplaceholder: true\n"
        else:
            text = f"# {agent['title']} ({scope})\n\nPlaceholder written by the mock provider.\n"
        f.write_text(text, encoding="utf-8")
        log(f"Wrote {f.relative_to(pdir)}")
    time.sleep(1)
    q = ("QUESTION: Who may close a nonconformity: any member (as today) or LocalMaster only? || RECOMMEND: Keep today's rule: "
         "any member of the location may close it || OPTIONS: LocalMaster only ; LocalMaster and GlobalMaster || "
         "WHY: EnergyManagement.ACT_Nonconformities_NewEdit has no role check before the status change") if stage == 4 else ""
    bad = os.environ.get("KSBMP_MOCK_ATTENTION", "")  # e.g. "S-1:10" simulates one blocking review finding
    marker = pdir / "logs" / f"mock-attention-{scope}-{stage}"
    always = bad == f"{scope}:{stage}:always"  # simulates a problem the agents can't fix
    if always or (bad == f"{scope}:{stage}" and not marker.exists()):
        marker.write_text("x")
        q += "\nSTATUS: ATTENTION: simulated blocking finding"
    else:
        q += "\nSTATUS: OK"
    ho = os.environ.get("KSBMP_MOCK_HANDOFF", "")  # e.g. "S-1:9:backend" makes stage 9 hand work to backend once
    hmark = pdir / "logs" / f"mock-handoff-{scope}-{stage}"
    if ho.startswith(f"{scope}:{stage}:") and not hmark.exists():
        hmark.write_text("x")
        q = q.replace("STATUS: OK", f"HANDOFF: {ho.split(':')[2]}: simulated request from stage {stage}\nSTATUS: OK")
    return {"summary": f"Mock run of {agent['title']} complete.\n{q}", "session_id": None, "cost_usd": 0,
            "usage": {"in": 0, "out": 0, "cached": 0}}
