"""Stage lifecycle and coordination.

Project stages 0–6 run once per project (analysis and design; one human checkpoint at 6).
Per slice (plan/slices.yaml): 7 develop (slice developer agent), 8 verify (platform, no AI), 9 review (reviewer).
Stages 10–12 (release) run once per project after the slices are done.
"""
import json
import time
import os
import re
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor

import yaml

from . import build_check, db, framework, runner, skeleton, structured
from .projects import content_hash, ensure_app_gitignore, git, list_files, project_dir, run_extraction

MAX_ROUNDS = 3
DEVELOP, VERIFY, REVIEW = 7, 8, 9
SLICE_STAGES = [DEVELOP, VERIFY, REVIEW]
BLOCKING = ("critical", "high")
_pool = ThreadPoolExecutor(max_workers=2)
_running = set()
_rlock = threading.Lock()


def _project(pid):
    p = db.one("SELECT * FROM projects WHERE id=?", pid)
    if not p:
        raise KeyError("project not found")
    return p


def latest_runs(pid):
    """Latest run per (stage, scope)."""
    rows = db.q("SELECT * FROM runs WHERE project_id=? ORDER BY id", pid)
    out = {}
    for r in rows:
        out[(r["stage"], r["scope"])] = r
    return out


def stage_status(pid):
    runs = latest_runs(pid)
    agents = framework.stage_agents()
    stages = []
    for a in agents:
        n = int(a["stage"])
        r = runs.get((n, "project"))
        stages.append({
            "stage": n, "title": a["title"], "agent": a["id"], "approver_role": (a.get("gate") or {}).get("approver_role"),
            "per_slice": n in SLICE_STAGES, "status": r["status"] if r else "not_started", "run": r,
        })
    return stages


def slices(pid):
    f = project_dir(pid) / "migration" / "plan" / "slices.yaml"
    if not f.exists():
        return []
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return []
    items = data.get("slices") if isinstance(data, dict) else data
    runs = latest_runs(pid)
    out = []
    for s in items or []:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        sid = str(s["id"])
        per = {n: (runs.get((n, sid)) or {}).get("status", "not_started") for n in SLICE_STAGES}
        done = per[REVIEW] == "approved"
        current = next((n for n in SLICE_STAGES if per[n] != "approved"), None)
        last = db.one("SELECT id, stage, status, attention, error, revision_comment, started_at FROM runs WHERE project_id=? AND scope=? "
                      "ORDER BY id DESC LIMIT 1", pid, sid)
        activity = None
        if last and not done:
            activity = {"stage": last["stage"], "status": last["status"], "run_id": last["id"], "started_at": last["started_at"],
                        "attention": (last["error"] if last["status"] == "failed" else last["attention"])
                        if last["status"] in ("awaiting_approval", "failed", "escalated") else None,
                        "fixing": (last["revision_comment"] or "").startswith(COORD)}
        out.append({"id": sid, "title": s.get("title", sid), "stories": s.get("stories") or [], "activity": activity,
                    "depends_on": s.get("depends_on") or [], "stages": per, "done": done,
                    "current_stage": current, "current_status": per.get(current) if current else "approved"})
    done_ids = {s["id"] for s in out if s["done"]}
    for s in out:
        s["locked"] = any(d not in done_ids for d in s["depends_on"])
    return out


def _log_writer(path):
    lock = threading.Lock()

    def log(msg):
        with lock, open(path, "a", encoding="utf-8") as fh:
            fh.write(msg.rstrip() + "\n")
    return log


def start_stage(pid, stage, scope="project", revision_comment=None, resume_session=None):
    project = _project(pid)
    key = (pid, stage, scope)
    with _rlock:
        if key in _running:
            raise RuntimeError("this stage is already running")
        _running.add(key)
    if not revision_comment:
        pend = take_pending_handoff(pid, scope, stage)
        if pend:
            revision_comment = "Requests from other agents (include them in this run):\n" + pend
    prev = db.one("SELECT * FROM runs WHERE project_id=? AND stage=? AND scope=? ORDER BY id DESC LIMIT 1", pid, stage, scope)
    rnd = (prev["round"] + 1) if (prev and revision_comment) else 1
    log_path = project_dir(pid) / "logs" / f"stage-{stage}-{scope}-{db.now():.0f}.log"
    run_id = db.exec_("INSERT INTO runs(project_id, stage, scope, round, status, started_at, log_path, revision_comment, provider) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", pid, stage, scope, rnd, "running", db.now(), str(log_path),
                      revision_comment, db.get_settings().get("provider"))
    _pool.submit(_execute, project, stage, scope, run_id, revision_comment, str(log_path), key, resume_session)
    return run_id


def _execute(project, stage, scope, run_id, revision_comment, log_path, key, resume_session=None):
    log = _log_writer(log_path)
    pid = project["id"]
    follow = None
    try:
        agent = framework.stage_agent(stage) if stage != 0 else None
        if stage == 0:
            summary, result = run_extraction(pid, log), {}
        elif agent.get("platform"):
            summary, result = verify_slice(project, scope, run_id, log), {}
        else:
            if scope != "project":
                if not skeleton.present(project_dir(pid) / "app"):
                    skeleton.apply(project_dir(pid) / "app", project["name"], log)
                if db.get_settings().get("provider") != "mock":
                    miss = runner.missing_tools(stage, project_dir(pid))
                    if miss:
                        raise RuntimeError("Install " + ", ".join(runner.TOOL_HELP[t] for t in miss)
                                           + " so the agent can build and test, then press Run again. No tokens were used.")
            result = runner.run_agent(project, agent, scope, revision_comment, log, run_id, resume_session)
            summary = result.get("summary", "")
            missing = [p for p in agent.get("outputs") or [] if not list_files(pid, [p])]
            if missing:
                blocked = [(d.get("tool_input") or {}).get("file_path") for d in result.get("denials") or []
                           if d.get("tool_name") in ("Write", "Edit", "MultiEdit")]
                if blocked:
                    raise RuntimeError(f"Claude Code blocked writing {', '.join(b for b in blocked if b)}. "
                                       "The allowed write rules are in the first lines of the log. "
                                       "Check for company-managed Claude Code settings that deny file writes.")
                raise RuntimeError(f"Required outputs missing: {', '.join(missing)}")
            if stage == REVIEW and scope != "project":
                summary = (summary or "") + "\n" + review_outcome(pid, scope, log)
            hooks = framework.hooks_for(agent.get("hook_key", ""))
            if hooks:
                log("Cross-cutting hooks for this stage: " + ", ".join(f"{a['id']}→{h['skill']}" for a, h in hooks))
        for line in re.findall(r"^\s*[-*]?\s*\**QUESTION:?\**:?\s*(.+)$", summary or "", re.M):
            q = parse_question(line)
            db.exec_("INSERT INTO questions(project_id, run_id, text, recommendation, options, rationale, created_at) "
                     "VALUES(?,?,?,?,?,?,?)", pid, run_id, q["text"], q["recommendation"], q["options"], q["rationale"], db.now())
        n_questions = len(re.findall(r"^\s*[-*]?\s*\**QUESTION:?\**:?\s*(.+)$", summary or "", re.M))
        u = result.get("usage") or {}
        db.exec_("UPDATE runs SET status='awaiting_approval', finished_at=?, summary=?, session_id=?, cost_usd=?, "
                 "tokens_in=?, tokens_out=?, tokens_cached=? WHERE id=?",
                 db.now(), summary, result.get("session_id"), result.get("cost_usd"),
                 u.get("in"), u.get("out"), u.get("cached"), run_id)
        if stage != VERIFY or scope == "project":  # verification checks structured files itself
            invalid = check_structured(project, scope, stage, run_id, log)
            if invalid:
                summary = (summary or "") + "\nSTATUS: ATTENTION: Files that don't parse: " + "; ".join(invalid)
        try:
            follow = coordinate(pid, run_id, stage, scope, summary, n_questions, result.get("session_id"), log)
        except Exception as e:  # noqa: BLE001
            log("Coordinator error: " + str(e))
            log(traceback.format_exc()[-2000:])
            db.exec_("UPDATE runs SET attention=? WHERE id=?",
                     f"The coordinator hit an error ({e}). Press Approve to move on, or Request changes.", run_id)
            follow = None
    except Exception as e:  # noqa: BLE001
        wait = usage_limit_wait(str(e))
        stalled = isinstance(e, runner.Stalled)
        if stalled and _stall_retries(pid, stage, scope) < 1:
            log(str(e) + " Trying again automatically.")
            db.exec_("UPDATE runs SET status='failed', finished_at=?, error=? WHERE id=?", db.now(),
                     str(e) + " The platform tried again automatically.", run_id)
            _schedule_resume(pid, stage, scope, 5)
        elif wait is not None:
            when = time.strftime("%H:%M", time.localtime(time.time() + wait))
            msg = (f"Your Claude usage limit was reached. The platform continues automatically at about {when} "
                   "(or press Continue / Run again once your limit has reset). No work was lost.")
            log("Usage limit reached: " + str(e)[:300])
            log(f"Will continue automatically in {wait // 60} minutes.")
            db.exec_("UPDATE runs SET status='failed', finished_at=?, error=? WHERE id=?", db.now(), msg, run_id)
            _schedule_resume(pid, stage, scope, wait)
        else:
            log("FAILED: " + str(e))
            log(traceback.format_exc()[-3000:])
            db.exec_("UPDATE runs SET status='failed', finished_at=?, error=? WHERE id=?", db.now(), str(e)[:2000], run_id)
    finally:
        with _rlock:
            _running.discard(key)
    if follow:  # after the key is released, so the coordinator may re-run this same stage
        try:
            follow()
        except Exception as e:  # noqa: BLE001
            log("Coordinator could not continue: " + str(e))
            log(traceback.format_exc()[-2000:])
            db.exec_("UPDATE runs SET attention=? WHERE id=? AND status='awaiting_approval'",
                     f"The coordinator could not continue ({e}). Press Approve to move on, or Request changes.", run_id)


LIMIT_RE = re.compile(r"(hit your (\d+-hour|weekly|usage) limit|usage limit|rate limit|out of usage credits|limit reached)", re.I)


def usage_limit_wait(text):
    """Seconds to wait when Claude Code stopped because of the account's usage limit; None for other errors."""
    if not LIMIT_RE.search(text or ""):
        return None
    m = re.search(r"resets\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*\(?(UTC)?\)?", text, re.I)
    if m:
        import datetime as _dt
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        ap = (m.group(3) or "").lower()
        if ap == "pm" and h != 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        now = _dt.datetime.now(_dt.timezone.utc)
        target = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if m.group(4) is None:  # no zone given: the message is in this machine's local time
            target = _dt.datetime.now().astimezone().replace(hour=h, minute=mi, second=0, microsecond=0)
            now = _dt.datetime.now().astimezone()
        if target <= now:
            target += _dt.timedelta(days=1)
        return int((target - now).total_seconds()) + 120  # a little after the reset
    return 30 * 60  # no reset time given: try again in 30 minutes


def _stall_retries(pid, stage, scope):
    """Automatic retries after a stall since the stage last succeeded (one retry, then a person decides)."""
    ok = db.one("SELECT COALESCE(MAX(id), 0) AS id FROM runs WHERE project_id=? AND stage=? AND scope=? AND status IN "
                "('approved','awaiting_approval')", pid, stage, scope)["id"]
    return db.one("SELECT COUNT(*) AS n FROM runs WHERE project_id=? AND stage=? AND scope=? AND id>? AND error LIKE ?",
                  pid, stage, scope, ok, "%tried again automatically%")["n"]


def _schedule_resume(pid, stage, scope, wait):
    """Continue the stopped stage after the usage limit resets (lost if the platform is restarted; Continue still works)."""
    def resume():
        try:
            if scope == "project":
                start_stage(pid, stage, "project")
            else:
                continue_slice(pid, scope)
        except Exception:  # noqa: BLE001
            pass
    t = threading.Timer(wait, resume)
    t.daemon = True
    t.start()


COORD = "[coordinator] "
FIX_ROUNDS = 2  # automatic fix rounds per slice/stage before a person is asked


def record_answer(qid, text, how):
    db.exec_("UPDATE questions SET status='answered', answer=?, answered_at=? WHERE id=? AND status='open'", text, db.now(), qid)
    q = db.one("SELECT * FROM questions WHERE id=?", qid)
    dec = project_dir(q["project_id"]) / "migration" / "docs" / "decisions.md"
    dec.parent.mkdir(parents=True, exist_ok=True)
    with open(dec, "a", encoding="utf-8") as fh:
        fh.write(f"\n## Decision Q{qid} ({how})\n**Question:** {q['text']}\n\n**Answer:** {text}\n"
                 + (f"\n**Agent's evidence:** {q['rationale']}\n" if q.get("rationale") else ""))
    return q


def _fix_plan(stage, scope, reason):
    """Which agent should fix a reported problem, and the instruction it gets."""
    if scope != "project" and stage == VERIFY:
        return DEVELOP, (f"The platform verified slice {scope} and found problems:\n{reason}\n"
                         f"Details: migration/reports/verification/{scope}.md and the build logs named there. Fix the cause, "
                         "keep the acceptance criteria, add the missing story tests (named 'ST-xx ACn: ...'), and don't "
                         "weaken, skip or delete tests. The platform verifies again after you.")
    if scope != "project" and stage == REVIEW:
        return DEVELOP, (f"The review of slice {scope} found blocking problems:\n{reason}\n"
                         f"Details: migration/reviews/{scope}.md and {scope}-findings.yaml. Fix each one in the code and "
                         "tests, then the platform verifies and the reviewer re-checks only these findings.")
    if reason.startswith("The agent did not report a status"):
        return stage, ("Check that your outputs are complete, then end your reply with the STATUS line.")
    return stage, (f"You reported: {reason}\nResolve it yourself. The Mendix model in migration/ir/ describes the complete "
                   "application: use it, your tools and the build. Where the model doesn't settle something, decide with your "
                   "best judgement and record it as an assumption. Report STATUS: ATTENTION only if a person must act "
                   "(missing access, or a business fact that cannot be inferred).")


def _checkpoint(stage, scope, mode):
    if mode == "every":
        return True
    return mode == "plan" and scope == "project" and stage == 6


HANDOFF_STAGE = {"develop": 7, "database": 7, "backend": 7, "contract": 7, "frontend": 7, "tests": 7, "review": 9,
                 "requirements": 1, "architecture": 3, "stories": 4, "design": 5, "plan": 6}


def parse_handoffs(summary):
    out = []
    for key, text in re.findall(r"^\s*[-*]?\s*\**HANDOFF:?\**:?\s*([A-Za-z-]+)\s*:\s*(.+)$", summary or "", re.M):
        k = key.lower().strip()
        if k in HANDOFF_STAGE:
            out.append((k, text.strip()))
    return out


def _pending_key(pid, scope, stage):
    return f"handoff:{pid}:{scope}:{stage}"


def add_pending_handoff(pid, scope, stage, text):
    k = _pending_key(pid, scope, stage)
    cur = db.get_settings().get(k) or ""
    db.set_setting(k, (cur + "\n" if cur else "") + "- " + text)


def take_pending_handoff(pid, scope, stage):
    k = _pending_key(pid, scope, stage)
    cur = db.get_settings().get(k)
    if cur:
        db.set_setting(k, "")
    return cur or None


def check_structured(project, scope, stage, run_id, log):
    """All YAML/JSON in the project must parse. Quoting slips are repaired by the platform; the rest goes to the
    build fixer (syntax only). Returns what is still broken."""
    pdir = project_dir(project["id"])
    problems = structured.check(pdir, log)
    if not problems or db.get_settings().get("provider") == "mock":
        return problems  # (no build fixer with simulated agents)
    session = None
    for attempt in (1, 2):
        log("Files that don't parse: " + "; ".join(problems))
        try:
            fx = runner.run_fixer(project, scope, stage, "These files don't parse; fix their syntax without changing their "
                                  "meaning:\n" + "\n".join(problems), log, run_id, attempt, session, kind="files")
            session = fx.get("session_id") or session
        except Exception as e:  # noqa: BLE001
            log(f"Build fixer could not run: {e}")
            break
        problems = structured.check(pdir, log)
        if not problems:
            log("Structured files repaired by the build fixer.")
            break
    return problems


FIXER_ROUNDS = 3


def build_and_fix(project, stage, scope, run_id, log):
    """Platform build; on failure the build fixer repairs it and the platform rebuilds, up to FIXER_ROUNDS times."""
    pid = project["id"]
    pdir = project_dir(pid)
    build = build_check.verify(stage, pdir, log, str(pdir / "logs" / f"build-run-{run_id}.log"))
    session, attempt = None, 0
    if db.get_settings().get("provider") == "mock":
        return build  # simulated agents: no build fixer
    while build[0] is False and not build[1].startswith("ENVIRONMENT:") and attempt < FIXER_ROUNDS:
        attempt += 1
        try:
            fx = runner.run_fixer(project, scope, stage, build[1], log, run_id, attempt, session)
        except Exception as e:  # noqa: BLE001
            log(f"Build fixer could not run: {e}")
            break
        session = fx.get("session_id") or session
        u = fx.get("usage") or {}
        db.exec_("UPDATE runs SET tokens_in=COALESCE(tokens_in,0)+?, tokens_out=COALESCE(tokens_out,0)+?, "
                 "tokens_cached=COALESCE(tokens_cached,0)+? WHERE id=?", u.get("in", 0), u.get("out", 0), u.get("cached", 0), run_id)
        st = attention_reason(fx.get("summary"), 0)
        explicit = re.search(r"^\s*\**STATUS:?\**:?\s*ATTENTION", fx.get("summary") or "", re.M | re.I)
        if st and explicit and not any(w in st.lower() for w in ("build", "test", "compile")):
            log(f"Build fixer says a person must act: {st}")
            return False, "ENVIRONMENT: " + st
        build = build_check.verify(stage, pdir, log, str(pdir / "logs" / f"build-run-{run_id}-fix{attempt}.log"))
        if build[0]:
            log(f"Build fixed by the build fixer (attempt {attempt}).")
    if build[0] is False and attempt:
        first = build[1].split("\n", 1)[0]
        build = (False, f"STILL FAILING after {attempt} build-fixer attempt(s): {first}\n" + build[1].split("\n", 1)[-1])
    return build


def _story_tests(pdir, stories):
    """Story ids that no test names (tests name the story they verify, e.g. 'ST-01 AC2: ...')."""
    app = pdir / "app"
    roots = [app / "backend" / "src" / "test", app / "frontend" / "src", app / "frontend" / "e2e"]
    text = []
    for r in roots:
        if not r.exists():
            continue
        for f in r.rglob("*"):
            if f.is_file() and "node_modules" not in f.parts and (
                    "src/test" in f.as_posix() or re.search(r"\.(test|spec)\.[jt]sx?$", f.name) or "e2e" in f.parts):
                try:
                    text.append(f.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    pass
    blob = "\n".join(text)
    return [s_ for s_ in stories if not re.search(r"(?<![A-Za-z0-9])" + re.escape(s_) + r"(?![A-Za-z0-9-])", blob)]


def verify_slice(project, scope, run_id, log):
    """Stage 8, run by the platform: facts, not opinions. Returns a summary ending with a STATUS line."""
    pid = project["id"]
    pdir = project_dir(pid)
    app = pdir / "app"
    if not skeleton.present(app):
        skeleton.apply(app, project["name"], log)
    if skeleton.sync_contract(pdir):
        log("Copied migration/contracts/openapi.yaml to app/contracts/")
    lines, problems, env = [f"# Verification of slice {scope}", ""], [], None
    bad_files = check_structured(project, scope, VERIFY, run_id, log)
    lines.append("- Structured files parse: " + ("yes" if not bad_files else "no: " + "; ".join(bad_files)))
    problems += [f"file does not parse: {b}" for b in bad_files]
    mock = db.get_settings().get("provider") == "mock" and os.environ.get("KSBMP_REAL_BUILD") != "1"
    if mock:
        log("Simulated agents: build and tests are not run (set KSBMP_REAL_BUILD=1 to run them).")
        lines.append("- Build and tests: not run (simulated agents)")
    else:
        miss = runner.missing_tools(VERIFY, pdir)
        if miss and os.environ.get("KSBMP_SKIP_BACKEND_BUILD") == "1":
            miss = [t for t in miss if t not in ("java", "mvn")]
        if miss:
            env = "Install " + ", ".join(runner.TOOL_HELP[t] for t in miss) + " so the platform can build and test, then press Continue."
        else:
            build = build_and_fix(project, VERIFY, scope, run_id, log)
            if build[0] is False:
                if build[1].startswith("ENVIRONMENT:"):
                    env = build[1][len("ENVIRONMENT: "):]
                else:
                    problems.append("build or tests fail: " + build[1])
            lines.append("- Build and tests: " + ("passed (" + build[1] + ")" if build[0] else
                                                  "nothing to build" if build[0] is None else "FAILED"))
    stories = next((s_["stories"] for s_ in slices(pid) if s_["id"] == scope), [])
    if stories:
        missing = _story_tests(pdir, stories)
        lines.append(f"- Stories with a test naming them: {len(stories) - len(missing)} of {len(stories)}"
                     + (f" (missing: {', '.join(missing)})" if missing else ""))
        if missing:
            problems.append("no test names these stories: " + ", ".join(missing)
                            + " (name tests like 'ST-01 AC2: ...' for every acceptance criterion)")
    rep = pdir / "migration" / "reports" / "verification" / f"{scope}.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text("\n".join(lines + ["", "Problems:" if problems else "No problems."] + [f"- {p_}" for p_ in problems]) + "\n",
                   encoding="utf-8")
    for l_ in lines[2:]:
        log(l_)
    if env:
        return "\n".join(lines) + "\nSTATUS: ATTENTION: ENVIRONMENT: " + env
    if problems:
        return "\n".join(lines) + "\nSTATUS: ATTENTION: " + " | ".join(p_.split("\n", 1)[0] for p_ in problems) + \
            "\nDETAILS:\n" + "\n".join(problems)
    return "\n".join(lines) + "\nSTATUS: OK"


def review_outcome(pid, scope, log):
    """Stage 9: the platform decides from the findings file. Only open critical/high slice findings block;
    project-wide findings go to migration/backlog.yaml."""
    pdir = project_dir(pid)
    f = pdir / "migration" / "reviews" / f"{scope}-findings.yaml"
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else None
    except yaml.YAMLError:
        structured.check(pdir, log)
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            return f"STATUS: ATTENTION: the findings file doesn't parse: {e}"
    if data is None:
        return "STATUS: ATTENTION: the reviewer wrote no findings file (migration/reviews/" + scope + "-findings.yaml)"
    findings = [x for x in (data.get("findings") if isinstance(data, dict) else data) or [] if isinstance(x, dict)]
    blocking = [x for x in findings if str(x.get("severity", "")).lower() in BLOCKING
                and str(x.get("scope", "slice")).lower() == "slice" and str(x.get("status", "open")).lower() != "resolved"]
    project_items = [x for x in findings if str(x.get("scope", "")).lower() == "project"]
    if project_items:
        bl = pdir / "migration" / "backlog.yaml"
        try:
            cur = (yaml.safe_load(bl.read_text(encoding="utf-8")) or {}).get("items") or [] if bl.exists() else []
        except yaml.YAMLError:
            cur = []
        known = {(str(i.get("title", "")).lower()) for i in cur}
        added = [{"from": f"review {scope}", "id": x.get("id"), "severity": x.get("severity"), "title": x.get("title"),
                  "fix": x.get("fix")} for x in project_items if str(x.get("title", "")).lower() not in known]
        if added:
            bl.write_text(yaml.safe_dump({"items": cur + added}, sort_keys=False, allow_unicode=True), encoding="utf-8")
            log(f"Review: {len(added)} project-wide item(s) added to migration/backlog.yaml (they don't block the slice)")
    log(f"Review: {len(findings)} finding(s), {len(blocking)} blocking (open critical/high in this slice)")
    if blocking:
        return "STATUS: ATTENTION: blocking review findings: " + " | ".join(
            f"{x.get('id')}: {x.get('title')} (fix: {x.get('fix')})" for x in blocking)
    return "STATUS: OK"


BUILD_WORDS = ("mvn", "maven", "build", "compile", "bash", "test", "npm", "jdk", "toolchain")


WHAT = {7: "development", 8: "verification", 9: "review"}


def _coord_rounds(pid, scope, target):
    """Coordinator rounds on a stage since a person last stepped in (a person's input earns fresh attempts)."""
    human = db.one("SELECT COALESCE(MAX(id), 0) AS id FROM runs WHERE project_id=? AND scope=? AND revision_comment IS NOT NULL "
                   "AND revision_comment NOT LIKE ?", pid, scope, COORD + "%")["id"]
    return db.one("SELECT COUNT(*) AS n FROM runs WHERE project_id=? AND scope=? AND stage=? AND revision_comment LIKE ? "
                  "AND id > ?", pid, scope, target, COORD + "%", human)["n"]


def record_decision(pid, title, text):
    dec = project_dir(pid) / "migration" / "docs" / "decisions.md"
    dec.parent.mkdir(parents=True, exist_ok=True)
    with open(dec, "a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n{text}\n")


def coordinate(pid, run_id, stage, scope, summary, n_questions, session_id, log):
    """Decide what happens after a stage: continue, send it back to an agent with fix instructions, or ask a person.
    Returns a follow-up action to run once this stage is no longer marked as running."""
    mode = db.get_settings().get("approval_mode", "plan")
    if stage == 0:
        if mode == "none":
            return lambda: approve(run_id, comment="Extraction complete.", approver="platform (coordinator)")
        log("Waiting for human approval.")
        return None
    # questions: take the agent's own recommendation (from the model evidence) unless every stage needs a person
    if n_questions and mode != "every":
        for q in db.q("SELECT * FROM questions WHERE run_id=? AND status='open'", run_id):
            ans = q.get("recommendation") or runner.DELEGATED
            record_answer(q["id"], ans, "decided by the agents from the model evidence")
        log(f"Coordinator: settled {n_questions} question(s) with the agent's recommendation; see docs/decisions.md.")
        n_questions = 0
    handoffs = parse_handoffs(summary) if mode != "every" else []
    if handoffs:
        back = []
        for key, text in handoffs:
            tgt = HANDOFF_STAGE[key]
            if (scope != "project" and tgt not in SLICE_STAGES) or (scope == "project" and tgt in SLICE_STAGES):
                tgt = None
            if tgt is None or tgt <= stage:
                if tgt is not None and tgt < stage and scope != "project":
                    back.append((tgt, key, text))
                else:
                    record_decision(pid, f"Handoff from stage {stage} to {key} (for the stage-6 checkpoint)", text)
            else:
                add_pending_handoff(pid, scope, tgt, f"From stage {stage}: {text}")
                log(f"Coordinator: handoff to {key} (stage {tgt}) will be given to it when it runs.")
        if back:
            tgt = min(t for t, _, _ in back)
            req = "\n".join(f"- ({k}) {t}" for _, k, t in back)
            done_rounds = _coord_rounds(pid, scope, tgt)
            if done_rounds < FIX_ROUNDS:
                comment = (f"Requests from stage {stage} ({WHAT.get(stage, 'stage ' + str(stage))}) of slice {scope}:\n{req}\n"
                           "Make these changes in the artifacts you own, keep the slice's acceptance criteria, and keep "
                           "structured files valid. The later stages run again after you.")
                db.exec_("INSERT INTO approvals(run_id, decision, comment, approver, at) VALUES(?,?,?,?,?)",
                         run_id, "handed_off", comment, "platform (coordinator)", db.now())
                db.exec_("UPDATE runs SET status='changes_requested' WHERE id=?", run_id)
                prev = db.one("SELECT session_id FROM runs WHERE project_id=? AND scope=? AND stage=? AND session_id IS NOT NULL "
                              "ORDER BY id DESC LIMIT 1", pid, scope, tgt)
                log(f"Coordinator: handing over to stage {tgt} ({len(back)} request(s)), round {done_rounds + 1} of {FIX_ROUNDS}.")
                return lambda: start_stage(pid, tgt, scope, revision_comment=COORD + comment,
                                           resume_session=(prev or {}).get("session_id"))
            log(f"Coordinator: stage {tgt} already had {FIX_ROUNDS} rounds; asking a person.")
            summary = (summary or "") + f"\nSTATUS: ATTENTION: Open handoffs to stage {tgt} after {FIX_ROUNDS} rounds: " + req.replace("\n", " ")
    reason = attention_reason(summary, n_questions)
    if reason and stage == DEVELOP and scope != "project" and any(w in reason.lower() for w in BUILD_WORDS):
        log("The slice developer couldn't verify the build itself; the platform verifies next (stage 8).")
        reason = None
    if reason and reason.startswith("ENVIRONMENT:"):
        reason = reason[len("ENVIRONMENT: "):]
        db.exec_("UPDATE runs SET attention=? WHERE id=?", reason, run_id)
        log("Needs you (no automatic fix possible): " + reason)
        return None
    if reason and stage == VERIFY and "DETAILS:" in (summary or ""):
        reason = summary.split("DETAILS:", 1)[1].strip()[:4000]
    if reason and mode != "every":
        target, comment = _fix_plan(stage, scope, reason)
        done_rounds = _coord_rounds(pid, scope, target)
        if done_rounds < FIX_ROUNDS:
            db.exec_("INSERT INTO approvals(run_id, decision, comment, approver, at) VALUES(?,?,?,?,?)",
                     run_id, "changes_requested", comment, "platform (coordinator)", db.now())
            db.exec_("UPDATE runs SET status='changes_requested', attention=? WHERE id=?", reason, run_id)
            prev = db.one("SELECT session_id FROM runs WHERE project_id=? AND scope=? AND stage=? AND session_id IS NOT NULL "
                          "ORDER BY id DESC LIMIT 1", pid, scope, target)
            log(f"Coordinator: '{reason}'. Sending it back to stage {target} (automatic fix {done_rounds + 1} of {FIX_ROUNDS}).")
            return lambda: start_stage(pid, target, scope, revision_comment=COORD + comment,
                                       resume_session=(prev or {}).get("session_id"))
        reason += f" (the coordinator tried {FIX_ROUNDS} automatic fixes)"
    if reason:
        db.exec_("UPDATE runs SET attention=? WHERE id=?", reason, run_id)
        log("Needs you: " + reason)
        return None
    if _checkpoint(stage, scope, mode):
        log("Checkpoint: waiting for your approval before the build starts." if stage == 6 else "Waiting for your approval.")
        if scope != "project":
            db.exec_("UPDATE runs SET attention=? WHERE id=?", "Approval of every stage is switched on (Platform admin).", run_id)
        return None
    log("Nothing needs fixing; the coordinator approves this stage and continues.")
    return lambda: approve(run_id, comment="Approved by the coordinator: agent reported OK.", approver="platform (coordinator)")


def attention_reason(summary, n_questions):
    """None when the stage can continue without a person; otherwise why someone must look."""
    m = re.findall(r"^\s*\**STATUS:?\**:?\s*(.+)$", summary or "", re.M | re.I)
    if n_questions:
        return f"The agent asked {n_questions} question(s); see My tasks."
    if not m:
        return "The agent did not report a status, so the platform can't tell whether everything works."
    last = m[-1].strip()
    if last.upper().startswith("OK"):
        return None
    return last.split(":", 1)[1].strip() if last.upper().startswith("ATTENTION") and ":" in last else last


def parse_question(line):
    """QUESTION: text || RECOMMEND: ... || OPTIONS: a ; b || WHY: ..."""
    parts = [p.strip() for p in line.split("||")]
    q = {"text": parts[0], "recommendation": None, "options": None, "rationale": None}
    for p in parts[1:]:
        key, _, val = p.partition(":")
        key, val = key.strip().upper(), val.strip()
        if key.startswith("RECOMMEND"):
            q["recommendation"] = val
        elif key.startswith("OPTION"):
            q["options"] = json.dumps([o.strip() for o in val.split(";") if o.strip()])
        elif key.startswith("WHY"):
            q["rationale"] = val
    return q


def _outputs_for(stage):
    if stage == 0:
        return ["ir/**", "inventory.yaml"]
    return framework.stage_agent(stage).get("outputs") or []


def approve(run_id, comment="", approver="local user"):
    r = db.one("SELECT * FROM runs WHERE id=?", run_id)
    if not r or r["status"] != "awaiting_approval":
        raise RuntimeError("run is not awaiting approval")
    files = list_files(r["project_id"], _outputs_for(r["stage"]))
    h = content_hash(files) if files else None
    db.exec_("INSERT INTO approvals(run_id, decision, comment, approver, at, content_hash) VALUES(?,?,?,?,?,?)",
             run_id, "approved", comment, approver, db.now(), h)
    db.exec_("UPDATE runs SET status='approved' WHERE id=?", run_id)
    pdir = project_dir(r["project_id"])
    ensure_app_gitignore(pdir / "app")
    for sub in ("migration", "app"):
        git(pdir / sub, "add", "-A")
        git(pdir / sub, "commit", "-q", "-m", f"Stage {r['stage']} ({r['scope']}) approved by {approver}. {h or ''}")
    if r["scope"] == "project" and r["stage"] == 6 and db.get_settings().get("approval_mode", "plan") in ("plan", "none"):
        db.set_setting(f"autopilot:{r['project_id']}", "on")  # plan approved: build all slices, pausing only when needed
        _continue_autopilot(r["project_id"])
    if r["scope"] != "project" and r["stage"] == REVIEW and db.get_settings().get(f"autopilot:{r['project_id']}") == "on":
        _continue_autopilot(r["project_id"])
    nxt = _next_stage(r["stage"], r["scope"])
    if nxt is not None and r["stage"] == 0 and (nxt, r["scope"]) in latest_runs(r["project_id"]):
        nxt = None  # re-extraction: don't re-run stage 1 automatically; the person decides
    if nxt is not None:
        start_stage(r["project_id"], nxt, r["scope"])
    return {"content_hash": h, "next_stage": nxt}


def _next_stage(stage, scope):
    if scope == "project" and stage < 6:
        return stage + 1
    if scope != "project" and stage < REVIEW:
        return stage + 1
    return None


def reject(run_id, comment, approver="local user"):
    r = db.one("SELECT * FROM runs WHERE id=?", run_id)
    if not r or r["status"] != "awaiting_approval":
        raise RuntimeError("run is not awaiting approval")
    if not comment.strip():
        raise RuntimeError("a comment is required when requesting changes")
    db.exec_("INSERT INTO approvals(run_id, decision, comment, approver, at) VALUES(?,?,?,?,?)",
             run_id, "changes_requested", comment, approver, db.now())
    db.exec_("UPDATE runs SET status='changes_requested' WHERE id=?", run_id)
    if r["round"] >= MAX_ROUNDS:
        db.exec_("UPDATE runs SET status='escalated' WHERE id=?", run_id)
        return {"escalated": True}
    if r["stage"] == 0:
        return {"rerun": start_stage(r["project_id"], 0, r["scope"])}
    # continue the agent's own session: it already knows the model and its outputs, so it only edits
    return {"rerun": start_stage(r["project_id"], r["stage"], r["scope"], revision_comment=comment,
                                 resume_session=r.get("session_id"))}


def recover_after_restart():
    """Runs that were in progress when the platform stopped can't finish; mark them so the board offers Continue."""
    n = db.exec_("UPDATE runs SET status='failed', finished_at=?, error=? WHERE status='running'", db.now(),
                 "Interrupted: the platform was stopped while this ran. Press Continue to run it again.")
    for p in db.q("SELECT id FROM projects"):  # repair YAML quoting slips left from earlier versions
        try:
            structured.check(project_dir(p["id"]))
        except Exception:  # noqa: BLE001
            pass
    return n


def continue_slice(pid, slice_id):
    """Pick up a slice wherever it stopped: re-run the first stage that isn't approved."""
    s = next((x for x in slices(pid) if x["id"] == slice_id), None)
    if not s:
        raise KeyError("slice not found")
    if s["done"]:
        return None
    st = s["current_stage"] or DEVELOP
    last = db.one("SELECT * FROM runs WHERE project_id=? AND scope=? AND stage=? ORDER BY id DESC LIMIT 1", pid, slice_id, st)
    if last and last["status"] == "awaiting_approval":
        raise RuntimeError("this stage is waiting for your review")
    rc = (last or {}).get("revision_comment")
    if last and last["status"] in ("changes_requested", "failed") and rc:
        return start_stage(pid, st, slice_id, revision_comment=rc, resume_session=last.get("session_id"))
    return develop_slice(pid, slice_id)


def develop_slice(pid, slice_id):
    s = next((x for x in slices(pid) if x["id"] == slice_id), None)
    if not s:
        raise KeyError("slice not found")
    if s["locked"]:
        raise RuntimeError(f"slice {slice_id} depends on unfinished slices: {', '.join(s['depends_on'])}")
    gate6 = latest_runs(pid).get((6, "project"))
    if not gate6 or gate6["status"] != "approved":
        raise RuntimeError("stage 6 (implementation planning) must be approved first")
    return start_stage(pid, s["current_stage"] or DEVELOP, slice_id)


def _continue_autopilot(pid):
    """'Develop all slices': start the next slice that is unlocked and not started."""
    for s in slices(pid):
        if not s["done"] and not s["locked"] and all(v == "not_started" for v in s["stages"].values()):
            try:
                develop_slice(pid, s["id"])
            except Exception:  # noqa: BLE001
                pass
            return
    db.set_setting(f"autopilot:{pid}", "off")  # nothing left to start


def set_autopilot(pid, on):
    db.set_setting(f"autopilot:{pid}", "on" if on else "off")
    if on:
        busy = any(any(v in ("running", "awaiting_approval", "failed", "escalated", "changes_requested")
                       for v in s["stages"].values()) and not s["done"] for s in slices(pid))
        if not busy:
            _continue_autopilot(pid)
    return {"autopilot": on}


def restart_build(pid):
    """Start the build phase again on the current stories and plan: the old app/ is archived, slice runs are cleared,
    and the next slice starts from the platform skeleton."""
    import shutil
    import time
    pdir = project_dir(pid)
    if any(k[1] != "project" for k in _running if k[0] == pid):
        raise RuntimeError("a slice is running; wait for it or stop Develop all first")
    app = pdir / "app"
    archived = None
    if app.exists() and any(app.iterdir()):
        archived = pdir / f"app-archive-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.move(str(app), str(archived))
    app.mkdir(exist_ok=True)
    if git(app, "init", "-q") is not None:
        git(app, "config", "user.email", "agents@migration-platform.local")
        git(app, "config", "user.name", "Migration Platform")
    ensure_app_gitignore(app)
    db.exec_("DELETE FROM runs WHERE project_id=? AND scope<>'project'", pid)
    db.exec_("DELETE FROM runs WHERE project_id=? AND scope='project' AND stage>?", pid, 6)
    db.set_setting(f"autopilot:{pid}", "off")
    for r in db.q("SELECT key FROM settings WHERE key LIKE ?", f"handoff:{pid}:%"):
        db.set_setting(r["key"], "")
    for sub in ("reviews", "reports/verification", "reports/tests"):
        d = pdir / "migration" / sub
        if d.exists():
            shutil.rmtree(d)
    return {"archived": archived.name if archived else None}


def pending_tasks():
    rows = db.q("SELECT r.*, p.name AS project_name FROM runs r JOIN projects p ON p.id=r.project_id "
                "WHERE r.status='awaiting_approval' ORDER BY r.finished_at DESC")
    for r in rows:
        try:
            a = framework.stage_agent(r["stage"])
            r["title"], r["approver_role"] = a["title"], (a.get("gate") or {}).get("approver_role")
        except KeyError:
            r["title"], r["approver_role"] = f"Stage {r['stage']}", None
    return rows
