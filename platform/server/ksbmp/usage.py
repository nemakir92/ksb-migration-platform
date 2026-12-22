"""Token consumption per project, agent, model and day (Platform admin → Usage).

Every agent call (stage agents and the build fixer) is recorded separately. Runs from before this table existed are
backfilled once from the runs table; there the build fixer's tokens are counted with the stage it repaired.
"""
import csv
import datetime as dt
import io

from . import db, framework


def record(project_id, run_id, stage, scope, agent, model, usage, cost):
    u = usage or {}
    if not (u.get("in") or u.get("out") or u.get("cached")):
        return
    db.exec_("INSERT INTO usage(project_id, run_id, stage, scope, agent, model, tokens_in, tokens_cached, tokens_out, cost_usd, at) "
             "VALUES(?,?,?,?,?,?,?,?,?,?,?)", project_id, run_id, stage, scope, agent, model,
             u.get("in", 0), u.get("cached", 0), u.get("out", 0), cost, db.now())


def backfill():
    if db.one("SELECT COUNT(*) AS n FROM usage")["n"]:
        return 0
    rows = db.q("SELECT id, project_id, stage, scope, tokens_in, tokens_cached, tokens_out, cost_usd, "
                "COALESCE(finished_at, started_at) AS at FROM runs WHERE tokens_in IS NOT NULL")
    for r in rows:
        a = framework.stage_agent(r["stage"]) or {}
        db.exec_("INSERT INTO usage(project_id, run_id, stage, scope, agent, model, tokens_in, tokens_cached, tokens_out, "
                 "cost_usd, at, backfilled) VALUES(?,?,?,?,?,?,?,?,?,?,?,1)", r["project_id"], r["id"], r["stage"], r["scope"],
                 a.get("id", f"stage-{r['stage']}"), None, r["tokens_in"] or 0, r["tokens_cached"] or 0, r["tokens_out"] or 0,
                 r["cost_usd"], r["at"])
    return len(rows)


def _rows(days=None, project=None):
    sql = ("SELECT u.*, p.name AS project_name FROM usage u LEFT JOIN projects p ON p.id = u.project_id WHERE 1=1")
    args = []
    if days:
        since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=int(days))).isoformat()
        sql += " AND u.at >= ?"
        args.append(since)
    if project:
        sql += " AND u.project_id = ?"
        args.append(project)
    return db.q(sql, *args)


def _total(r):
    return (r["tokens_in"] or 0) + (r["tokens_cached"] or 0) + (r["tokens_out"] or 0)


def summary(days=None, project=None):
    rows = _rows(days, project)
    agents_meta = framework.load()["agents"]
    title = {k: v.get("title", k) for k, v in agents_meta.items()}
    tot = {"input": 0, "cached": 0, "output": 0, "cost_usd": 0.0, "calls": len(rows)}
    by_agent, by_project, by_day, by_model, table = {}, {}, {}, {}, {}
    for r in rows:
        t = _total(r)
        tot["input"] += r["tokens_in"] or 0
        tot["cached"] += r["tokens_cached"] or 0
        tot["output"] += r["tokens_out"] or 0
        tot["cost_usd"] += r["cost_usd"] or 0
        a = r["agent"] or "unknown"
        by_agent[a] = by_agent.get(a, 0) + t
        pk = r["project_id"]
        pr = by_project.setdefault(pk, {"project": pk, "name": r["project_name"] or pk, "total": 0, "agents": {}})
        pr["total"] += t
        pr["agents"][a] = pr["agents"].get(a, 0) + t
        day = (r["at"] or "")[:10]
        by_day[day] = by_day.get(day, 0) + t
        if r["model"]:
            by_model[r["model"]] = by_model.get(r["model"], 0) + t
        k = (pk, a)
        row = table.setdefault(k, {"project": pr["name"], "project_id": pk, "agent": a, "agent_title": title.get(a, a),
                                   "input": 0, "cached": 0, "output": 0, "cost_usd": 0.0, "calls": 0})
        row["input"] += r["tokens_in"] or 0
        row["cached"] += r["tokens_cached"] or 0
        row["output"] += r["tokens_out"] or 0
        row["cost_usd"] += r["cost_usd"] or 0
        row["calls"] += 1
    agents = sorted(by_agent.items(), key=lambda x: -x[1])
    return {
        "totals": {**tot, "total": tot["input"] + tot["cached"] + tot["output"]},
        "agents": [{"agent": a, "title": title.get(a, a), "total": v} for a, v in agents],
        "projects": sorted(by_project.values(), key=lambda x: -x["total"]),
        "days": [{"day": d, "total": v} for d, v in sorted(by_day.items()) if d],
        "models": [{"model": m, "total": v} for m, v in sorted(by_model.items(), key=lambda x: -x[1])],
        "table": sorted(table.values(), key=lambda x: -(x["input"] + x["cached"] + x["output"])),
        "backfilled": bool(db.one("SELECT 1 AS x FROM usage WHERE backfilled=1 LIMIT 1")),
    }


def to_csv(days=None, project=None):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["project", "agent", "input_tokens", "cached_tokens", "output_tokens", "total_tokens", "cost_usd_estimate", "calls"])
    for r in summary(days, project)["table"]:
        w.writerow([r["project"], r["agent"], r["input"], r["cached"], r["output"], r["input"] + r["cached"] + r["output"],
                    round(r["cost_usd"], 4), r["calls"]])
    return out.getvalue()
