"""Load agents, skills, security profiles and design systems from the framework library."""
import re
from functools import lru_cache
from pathlib import Path

import yaml

from .config import FRAMEWORK_DIR, REPO_ROOT

_FM = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def parse_md(path: Path):
    text = path.read_text(encoding="utf-8")
    m = _FM.match(text)
    if not m:
        return {}, text
    return (yaml.safe_load(m.group(1)) or {}), m.group(2)


@lru_cache(maxsize=1)
def load():
    agents, skills, profiles, design_systems = {}, {}, {}, {}
    for p in sorted(FRAMEWORK_DIR.glob("agents/*/*.md")):
        fm, body = parse_md(p)
        fm["_path"] = str(p.relative_to(REPO_ROOT))
        fm["_body"] = body
        agents[fm["id"]] = fm
    for p in sorted(FRAMEWORK_DIR.glob("skills/*/*/SKILL.md")):
        fm, body = parse_md(p)
        rules = p.parent / "rules.yaml"
        fm["_path"] = str(p.relative_to(REPO_ROOT))
        fm["_body"] = body
        fm["_rules"] = rules.read_text(encoding="utf-8") if rules.exists() else None
        skills[fm["id"]] = fm
    for d in sorted(FRAMEWORK_DIR.glob("security-profiles/*")):
        fm, body = parse_md(d / "PROFILE.md")
        controls = d / "controls.yaml"
        fm["_body"] = body
        fm["_controls"] = controls.read_text(encoding="utf-8") if controls.exists() else ""
        profiles[fm.get("id", d.name)] = fm
    for d in sorted(FRAMEWORK_DIR.glob("design-systems/*")):
        wm = d / "widget-map.yaml"
        design_systems[d.name] = {"id": d.name, "widget_map": wm.read_text(encoding="utf-8") if wm.exists() else ""}
    agents_md = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    return {"agents": agents, "skills": skills, "profiles": profiles, "design_systems": design_systems, "agents_md": agents_md}


def reload():
    load.cache_clear()
    return load()


def stage_agents():
    """Stage agents ordered by stage number."""
    a = [x for x in load()["agents"].values() if x.get("kind") == "stage"]
    return sorted(a, key=lambda x: int(x["stage"]))


def stage_agent(stage: int):
    for a in stage_agents():
        if int(a["stage"]) == stage:
            return a
    raise KeyError(f"no agent for stage {stage}")


def hooks_for(hook_key: str):
    """Cross-cutting (agent, skill) pairs hooked to a stage key."""
    out = []
    for a in load()["agents"].values():
        if a.get("kind") != "cross-cutting":
            continue
        for h in a.get("hooks") or []:
            if h.get("stage") in (hook_key, "all", "*"):
                out.append((a, h))
    return out


def public_view():
    """Framework data for the UI, without large bodies."""
    f = load()
    agents = [{k: v for k, v in a.items() if k not in ("_body",)} | {"body": a["_body"]} for a in f["agents"].values()]
    skills = [{k: v for k, v in s.items() if k not in ("_body", "_rules")} | {"body": s["_body"], "rules": s["_rules"]} for s in f["skills"].values()]
    profiles = [{k: v for k, v in p.items() if k not in ("_body", "_controls")} | {"body": p["_body"], "controls": p["_controls"]} for p in f["profiles"].values()]
    return {"agents": agents, "skills": skills, "profiles": profiles, "design_systems": list(f["design_systems"].values())}
