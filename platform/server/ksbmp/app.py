"""HTTP API and static web app."""
import re
import shutil

import yaml
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import build_check, skeleton, usage, runner, db, framework, orchestrator, projects, setup_check
from .config import PLATFORM_VERSION, WEB_DIST

app = FastAPI(title="KSB Migration Platform", version=PLATFORM_VERSION)
orchestrator.recover_after_restart()
usage.backfill()


def _err(e, code=400):
    raise HTTPException(status_code=code, detail=str(e))


# ---------- platform ----------
@app.get("/api/health")
def health():
    return {"ok": True, "version": PLATFORM_VERSION}


@app.get("/api/settings")
def get_settings():
    s = db.get_settings()
    s.pop("anthropic_api_key", None)
    s["has_api_key"] = bool(db.get_settings().get("anthropic_api_key"))
    s["version"] = PLATFORM_VERSION
    return s


class SettingsIn(BaseModel):
    org_name: str | None = None
    platform_name: str | None = None
    default_theme: str | None = None
    provider: str | None = None
    model_override: str | None = None
    stage_timeout_minutes: str | None = None
    effort: str | None = None
    idle_timeout_minutes: str | None = None
    approval_mode: str | None = None
    anthropic_api_key: str | None = None


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    for k, v in body.model_dump(exclude_none=True).items():
        if k == "provider" and v not in ("claude_code", "api_key", "mock"):
            _err("unknown provider")
        db.set_setting(k, v)
    return get_settings()


@app.get("/api/setup-check")
def setup():
    return setup_check.check()


@app.post("/api/setup-check/test-claude")
def test_claude():
    return setup_check.test_claude()


@app.get("/api/framework")
def get_framework():
    return framework.public_view()


@app.post("/api/framework/reload")
def reload_framework():
    framework.reload()
    return {"ok": True}


# ---------- projects ----------
@app.get("/api/projects")
def list_projects():
    out = []
    for p in db.q("SELECT * FROM projects ORDER BY created_at DESC"):
        st = orchestrator.stage_status(p["id"])
        approved = sum(1 for s in st if s["status"] == "approved" and not s["per_slice"])
        current = next((s for s in st if s["status"] != "approved" and not s["per_slice"]), None)
        out.append(p | {"approved_stages": approved, "current": current and {k: current[k] for k in ("stage", "title", "status")}})
    return out


@app.post("/api/projects")
async def create_project(name: str = Form(...), file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".mpk"):
        _err("please upload a Mendix .mpk file")
    tmp = Path(tempfile.mkstemp(suffix=".mpk")[1])
    with open(tmp, "wb") as out:
        shutil.copyfileobj(file.file, out)
    pid = projects.create_project(name.strip() or file.filename, tmp)
    orchestrator.start_stage(pid, 0)
    return {"id": pid}


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = db.one("SELECT * FROM projects WHERE id=?", pid)
    if not p:
        _err("not found", 404)
    pdir = projects.project_dir(pid)
    inv = pdir / "migration" / "inventory.yaml"
    return p | {
        "stages": orchestrator.stage_status(pid),
        "slices": orchestrator.slices(pid),
        "questions": db.q("SELECT * FROM questions WHERE project_id=? ORDER BY id DESC", pid),
        "inventory": inv.read_text(encoding="utf-8") if inv.exists() else None,
        "workspace": str(pdir),
        "autopilot": db.get_settings().get(f"autopilot:{pid}") == "on",
        # slice runs from before v0.2 (old stages 7-11 meant database/backend/frontend/review/tests)
        "legacy_build": bool(db.one("SELECT 1 AS x FROM runs WHERE project_id=? AND scope<>'project' AND stage>=10", pid)),
        "tokens": db.one("SELECT COALESCE(SUM(tokens_in),0) AS input, COALESCE(SUM(tokens_cached),0) AS cached, "
                         "COALESCE(SUM(tokens_out),0) AS output, COUNT(tokens_in) AS runs FROM runs WHERE project_id=?", pid),
    }


class ProjectSettingsIn(BaseModel):
    design_system: str | None = None
    security_profiles: str | None = None
    closed: int | None = None


@app.put("/api/projects/{pid}")
def update_project(pid: str, body: ProjectSettingsIn):
    for k, v in body.model_dump(exclude_none=True).items():
        db.exec_(f"UPDATE projects SET {k}=? WHERE id=?", v, pid)  # keys are fixed by the model above
    return get_project(pid)


@app.post("/api/projects/{pid}/stages/{stage}/run")
def run_stage(pid: str, stage: int, scope: str = "project"):
    try:
        return {"run_id": orchestrator.start_stage(pid, stage, scope)}
    except Exception as e:  # noqa: BLE001
        _err(e)


class Autopilot(BaseModel):
    on: bool


@app.post("/api/projects/{pid}/autopilot")
def autopilot(pid: str, body: Autopilot):
    projects.project_dir(pid)
    return orchestrator.set_autopilot(pid, body.on)


def _story(f):
    try:
        if f.suffix in (".yaml", ".yml"):
            d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            if isinstance(d, dict):
                acc = d.get("acceptance") or d.get("acceptance_criteria") or []
                return {"id": str(d.get("id") or f.stem), "title": d.get("title") or f.stem, "epic": d.get("epic"),
                        "as_a": d.get("as_a"), "acceptance": [a if isinstance(a, str) else yaml.safe_dump(a, sort_keys=False).strip() for a in acc] if isinstance(acc, list) else [str(acc)],
                        "inferred": bool(d.get("inferred")), "source": d.get("source") or [], "path": f.name}
        text = f.read_text(encoding="utf-8")
        title = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")), f.stem)
        return {"id": f.stem, "title": title, "epic": None, "as_a": None, "acceptance": [], "inferred": False, "source": [], "path": f.name, "text": text[:4000]}
    except Exception:  # noqa: BLE001
        return {"id": f.stem, "title": f.stem, "acceptance": [], "source": [], "path": f.name}


@app.get("/api/projects/{pid}/stories")
def stories(pid: str):
    d = projects.project_dir(pid) / "migration" / "stories"
    if not d.exists():
        return []
    def is_story(f):  # skip index, coverage and readme files the analyst keeps next to the stories
        stem = f.stem.lower()
        return f.is_file() and f.suffix in (".yaml", ".yml", ".md") and not stem.startswith(("readme", "index", "coverage", "_"))
    files = [f for f in sorted(d.rglob("*")) if is_story(f)]
    return [_story(f) for f in files]


@app.get("/api/admin/usage")
def usage_summary(days: int | None = None, project: str | None = None):
    return usage.summary(days, project)


@app.get("/api/admin/usage.csv")
def usage_csv(days: int | None = None, project: str | None = None):
    from fastapi.responses import Response
    return Response(usage.to_csv(days, project), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=token-usage.csv"})


@app.post("/api/projects/{pid}/restart-build")
def restart_build(pid: str):
    """Build phase again from the skeleton, on the approved stories and plan. The old app/ is archived."""
    try:
        return orchestrator.restart_build(pid)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/projects/{pid}/backlog")
def backlog(pid: str):
    f = projects.project_dir(pid) / "migration" / "backlog.yaml"
    if not f.exists():
        return []
    try:
        return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("items") or []
    except yaml.YAMLError:
        return []


@app.post("/api/projects/{pid}/slices/{slice_id}/continue")
def continue_slice(pid: str, slice_id: str):
    try:
        return {"run_id": orchestrator.continue_slice(pid, slice_id)}
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/projects/{pid}/slices/{slice_id}/develop")
def develop(pid: str, slice_id: str):
    try:
        return {"run_id": orchestrator.develop_slice(pid, slice_id)}
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/projects/{pid}/runs")
def project_runs(pid: str, stage: int | None = None, scope: str | None = None):
    sql, args = "SELECT id, stage, scope, round, status, started_at, finished_at FROM runs WHERE project_id=?", [pid]
    if stage is not None:
        sql += " AND stage=?"; args.append(stage)
    if scope is not None:
        sql += " AND scope=?"; args.append(scope)
    return db.q(sql + " ORDER BY id", *args)


@app.get("/api/runs/{run_id}")
def get_run(run_id: int):
    r = db.one("SELECT * FROM runs WHERE id=?", run_id)
    if not r:
        _err("not found", 404)
    log = Path(r["log_path"]).read_text(encoding="utf-8") if r["log_path"] and Path(r["log_path"]).exists() else ""
    files = []
    try:
        outs = orchestrator._outputs_for(r["stage"])
        pdir = projects.project_dir(r["project_id"])
        files = [str(p.relative_to(pdir)) for p in projects.list_files(r["project_id"], outs)][:500]
    except Exception:  # noqa: BLE001
        pass
    return r | {"log": log[-60000:], "files": files,
                "approvals": db.q("SELECT * FROM approvals WHERE run_id=? ORDER BY id", run_id)}


class Decision(BaseModel):
    comment: str = ""


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: int, body: Decision):
    try:
        return orchestrator.approve(run_id, body.comment)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/runs/{run_id}/request-changes")
def request_changes(run_id: int, body: Decision):
    try:
        return orchestrator.reject(run_id, body.comment)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/projects/{pid}/files")
def file_tree(pid: str, sub: str = "migration"):
    if sub not in ("migration", "app"):
        _err("bad folder")
    return projects.tree(pid, sub)


@app.get("/api/projects/{pid}/file")
def read_file(pid: str, path: str):
    try:
        return {"path": path, "content": projects.read_file(pid, path)}
    except Exception as e:  # noqa: BLE001
        _err(e)


class Answer(BaseModel):
    answer: str


def _record_answer(qid, text, how):
    return orchestrator.record_answer(qid, text, how)


@app.post("/api/questions/{qid}/answer")
def answer(qid: int, body: Answer):
    if not body.answer.strip():
        _err("answer is empty")
    return _record_answer(qid, body.answer.strip(), "answered by local user")


@app.post("/api/questions/{qid}/accept")
def accept_recommendation(qid: int):
    """One click: take the agent's recommendation, or hand the decision to the agents if there is none."""
    q = db.one("SELECT * FROM questions WHERE id=?", qid)
    if not q:
        _err("not found", 404)
    if q.get("recommendation"):
        return _record_answer(qid, q["recommendation"], "recommendation accepted by local user")
    return _record_answer(qid, runner.DELEGATED, "delegated to agents by local user")


@app.post("/api/questions/accept-all")
def accept_all(project_id: str | None = None):
    rows = db.q("SELECT id FROM questions WHERE status='open'" + (" AND project_id=?" if project_id else ""),
                *([project_id] if project_id else []))
    for r in rows:
        accept_recommendation(r["id"])
    return {"accepted": len(rows)}


@app.get("/api/tasks")
def tasks():
    return {"approvals": orchestrator.pending_tasks(),
            "questions": db.q("SELECT qq.*, p.name AS project_name FROM questions qq JOIN projects p ON p.id=qq.project_id "
                              "WHERE qq.status='open' ORDER BY qq.id DESC")}


@app.post("/api/projects/{pid}/run-app")
def run_app(pid: str):
    appdir = projects.project_dir(pid) / "app"
    compose = next((appdir / n for n in ("docker-compose.yml", "compose.yaml", "compose.yml") if (appdir / n).exists()), None)
    if not compose:
        _err("No docker-compose.yml in the generated app yet. It is created by the DevOps stage or the foundation slice.")
    if not shutil.which("docker"):
        _err("Docker is not installed (see Setup check).")
    pdir = projects.project_dir(pid)
    skeleton.sync_contract(pdir)
    dockerfile = appdir / "frontend" / "Dockerfile"
    if dockerfile.exists():  # v0.2.0 skeleton used Alpine; Vite's native tools need glibc
        t = dockerfile.read_text(encoding="utf-8")
        if "FROM node:22-alpine AS build" in t:
            dockerfile.write_text(t.replace("FROM node:22-alpine AS build", "FROM node:22-slim AS build"), encoding="utf-8")
    log_file = pdir / "logs" / "run-app.log"

    def up():
        r = subprocess.run(["docker", "compose", "-f", str(compose), "up", "-d", "--build"], cwd=appdir,
                           capture_output=True, text=True, timeout=1800)
        out = r.stdout + r.stderr
        log_file.write_text(out, encoding="utf-8")
        return r.returncode == 0, out

    ok, out = up()
    attempt, session = 0, None
    project = projects.get_project(pid) if hasattr(projects, "get_project") else db.one("SELECT * FROM projects WHERE id=?", pid)
    while not ok and attempt < 2 and db.get_settings().get("provider") != "mock" and \
            not any(x in out for x in ("Cannot connect to the Docker daemon", "permission denied while trying to connect")):
        attempt += 1
        errs = build_check.first_errors(out, 30)
        try:
            fx = runner.run_fixer(project, "app", 8, "Starting the app with `docker compose up --build` failed. Make the Docker "
                                  f"build work (Dockerfiles, package.json/package-lock.json, pom.xml). Full output: {log_file}\n"
                                  + "\n".join(errs), lambda m: None, 0, attempt, session)
            session = fx.get("session_id") or session
        except Exception:  # noqa: BLE001
            break
        ok, out = up()
    if not ok:
        errs = build_check.first_errors(out, 12)
        hint = " Docker isn't running: start Docker Desktop." if "Cannot connect to the Docker daemon" in out else ""
        _err("Starting the app failed" + (f" (the build fixer tried {attempt}x)" if attempt else "") + ":" + hint + "\n"
             + "\n".join(errs) + f"\nFull output: {log_file}")
    port = "3000"
    m = re.search(r"frontend:[\s\S]*?ports:\s*\[?\s*\"?(\d+):", compose.read_text(encoding="utf-8"))
    if m:
        port = m.group(1)
    return {"ok": True, "output": out[-2000:], "url": f"http://localhost:{port}"}


# ---------- web app ----------
if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        f = WEB_DIST / full_path
        if full_path and f.is_file() and WEB_DIST in f.resolve().parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")
else:
    @app.get("/")
    def no_ui():
        return JSONResponse({"message": "Web UI not built. Run: cd platform/web && npm install && npm run build"})
