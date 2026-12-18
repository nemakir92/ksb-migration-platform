"""Load and validate the framework library.

Usage: python loader.py <framework-dir>

Checks: every agent and skill has valid front matter; every skill an agent
references exists; every hook names a real stage key and a skill the agent lists;
skill ids are unique; rules files exist where declared.
"""
import glob, os, re, sys

def front_matter(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise ValueError(f"{path}: no front matter")
    data = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if mm:
            k, v = mm.groups()
            if v.startswith("[") and v.endswith("]"):
                v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
            data[k] = v
    try:
        import yaml
        data["_yaml"] = yaml.safe_load(m.group(1)) or {}
    except Exception as e:  # noqa: BLE001
        data["_yaml_error"] = str(e)
    data["_hooks"] = re.findall(r"\{ stage: ([\w*-]+), skill: ([\w-]+)", m.group(1))
    return data

def main(root):
    errors = []
    skills = {}
    for p in glob.glob(os.path.join(root, "skills", "*", "*", "SKILL.md")):
        fm = front_matter(p)
        sid = fm.get("id")
        if sid in skills:
            errors.append(f"duplicate skill id {sid}")
        skills[sid] = fm
        if fm.get("rules") not in (None, "null") and not os.path.exists(os.path.join(os.path.dirname(p), fm["rules"])):
            errors.append(f"{sid}: rules file missing")
    agents = {}
    for p in glob.glob(os.path.join(root, "agents", "*", "*.md")):
        fm = front_matter(p)
        agents[fm["id"]] = fm
        for k in ("id", "kind", "version", "skills"):
            if k not in fm:
                errors.append(f"{p}: missing {k}")
        for s in fm.get("skills", []):
            if s not in skills:
                errors.append(f"{fm['id']}: unknown skill {s}")
    keys = {a.get("hook_key") for a in agents.values() if a.get("kind") == "stage"}
    for a in agents.values():
        for stage, skill in a["_hooks"]:
            if stage not in ("*", "all") and stage not in keys:
                errors.append(f"{a['id']}: hook on unknown stage {stage}")
            if skill not in a.get("skills", []):
                errors.append(f"{a['id']}: hook skill {skill} not in its skills list")
    for a in agents.values():
        # every output must be inside a declared write path, or Claude Code will block saving it
        y = a.get("_yaml") or {}
        if a.get("_yaml_error"):
            errors.append(f"{a['id']}: front matter is not valid YAML: {a['_yaml_error']}")
        writes = [str(w).split("*")[0].rstrip("/") for w in (y.get("permissions") or {}).get("write") or []]
        for o in y.get("outputs") or []:
            base = str(o).split("*")[0].rstrip("/")
            if writes and not any(base == w or base.startswith(w + "/") for w in writes):
                errors.append(f"{a['id']}: output {o} not covered by permissions.write {writes}")
    own = os.path.join(root, "OWNERSHIP.md")
    if os.path.exists(own):
        table = [l for l in open(own, encoding="utf-8").read().splitlines() if l.startswith("| `")]
        if not table:
            errors.append("OWNERSHIP.md: no artifact table found")
        for row in table:
            cells = [c.strip() for c in row.strip("|").split("|")]
            if len(cells) < 2 or not cells[1]:
                errors.append(f"OWNERSHIP.md: artifact without owner: {cells[0]}")
                continue
            for name in re.findall(r"\b([a-z]+(?:-[a-z]+)+)\b", cells[1] + " " + (cells[2] if len(cells) > 2 else "")):
                if name not in agents and name not in ("read-only",):
                    errors.append(f"OWNERSHIP.md: unknown agent {name} in row {cells[0]}")
    else:
        errors.append("OWNERSHIP.md missing")
    kinds = {}
    for a in agents.values():
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    print(f"agents: {len(agents)} {kinds}")
    print(f"skills: {len(skills)} in {len({s['group'] for s in skills.values()})} groups")
    if errors:
        print("\n".join("ERROR " + e for e in errors))
        sys.exit(1)
    print("OK: every reference resolves")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "framework")
