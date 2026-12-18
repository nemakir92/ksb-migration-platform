"""Every YAML/JSON file in a project must parse. Common syntax slips are repaired automatically, without an agent."""
import json
import re
from pathlib import Path

import yaml

from .projects import IGNORED_DIRS

SKIP_DIRS = IGNORED_DIRS | {".git", ".raw-ir", "ir", "templates", "source", "logs"}
# key: value, where value is a plain scalar (not quoted, not a flow collection, block scalar, anchor or alias)
_PLAIN = re.compile(r"""^(?P<head>\s*(?:-\s+)?(?:"[^"]*"|'[^']*'|[^\s:#'"{}\[\],&*!|>%@`][^:#]*?)\s*:\s+)(?P<val>[^'"\[{|>&*!#\s].*?)\s*$""")


def files(pdir: Path):
    for top in ("migration", "app"):
        root = pdir / top
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.suffix not in (".yaml", ".yml", ".json") or not p.is_file():
                continue
            rel = p.relative_to(pdir).parts
            if SKIP_DIRS.intersection(rel) or p.name == "package-lock.json":
                continue
            if p.suffix == ".json" and re.match(r"(ts|js)config.*\.json$|\.eslintrc|devcontainer", p.name):
                continue
            yield p


def _parse(p: Path, text: str):
    if p.suffix == ".json":
        return [json.loads(text)]
    return list(yaml.safe_load_all(text))


def repair_yaml(text: str, max_fixes=200):
    """Quote plain scalars that break parsing (e.g. 'summary: Personal data (GDPR): names'). Returns (text, fixes)."""
    fixes = []
    for _ in range(max_fixes):
        try:
            list(yaml.safe_load_all(text))
            return text, fixes
        except yaml.MarkedYAMLError as e:
            mark = e.problem_mark or e.context_mark
            if mark is None:
                return None, fixes
            lines = text.split("\n")
            fixed = False
            for n in (mark.line, mark.line - 1):  # some errors point at the line after
                if 0 <= n < len(lines):
                    m = _PLAIN.match(lines[n])
                    if m and (":" in m.group("val") or "#" in m.group("val") or m.group("val").startswith(("%", "@", "`"))):
                        lines[n] = m.group("head") + json.dumps(m.group("val"), ensure_ascii=False)
                        fixes.append(n + 1)
                        fixed = True
                        break
            if not fixed:
                return None, fixes
            text = "\n".join(lines)
        except yaml.YAMLError:
            return None, fixes
    return None, fixes


def check(pdir: Path, log=None, repair=True):
    """Returns the problems left after automatic repair: ['path: message', ...]."""
    problems = []
    for p in files(pdir):
        rel = p.relative_to(pdir).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            problems.append(f"{rel}: not UTF-8 ({e})")
            continue
        try:
            docs = _parse(p, text)
        except Exception as e:  # noqa: BLE001
            if repair and p.suffix in (".yaml", ".yml"):
                new, fixes = repair_yaml(text)
                if new is not None:
                    p.write_text(new, encoding="utf-8")
                    if log:
                        log(f"Auto-repaired YAML quoting in {rel} (line {', '.join(map(str, fixes))})")
                    continue
            problems.append(f"{rel}: {str(e).replace(chr(10), ' ')[:300]}")
            continue
        if p.name == "openapi.yaml" and "contracts" in p.parts:
            d = docs[0] if docs else None
            if not (isinstance(d, dict) and d.get("openapi") and d.get("paths")):
                problems.append(f"{rel}: not an OpenAPI document (needs openapi and paths)")
    return problems
