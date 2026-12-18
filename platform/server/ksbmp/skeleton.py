"""The platform's project skeleton: a Spring Boot + React app that already builds and passes its tests.

It is applied to `app/` before the first slice, so agents start from a proven build setup instead of inventing
pom.xml, package.json, test setup and API generation slice by slice.
"""
import re
import shutil
from pathlib import Path

from .config import FRAMEWORK_DIR

TEMPLATE = FRAMEWORK_DIR / "templates" / "spring-react"
TEXT = {".java", ".xml", ".yml", ".yaml", ".json", ".ts", ".tsx", ".html", ".css", ".md", ".sql", ".conf", ""}


def names(project_name: str):
    base = re.sub(r"[^a-z0-9]", "", project_name.lower()) or "app"
    if base[0].isdigit():
        base = "app" + base
    return {"APP_NAME": project_name, "ARTIFACT": base, "PACKAGE": f"com.ksb.{base}", "DB_NAME": base,
            "PACKAGE_PATH": f"com/ksb/{base}"}


def present(app: Path) -> bool:
    return (app / "backend" / "pom.xml").exists() and (app / "frontend" / "package.json").exists()


def apply(app: Path, project_name: str, log=None):
    """Copy the template into app/, filling in names. Never overwrites existing files."""
    v = names(project_name)
    written = 0
    for src in TEMPLATE.rglob("*"):
        if src.is_dir() or "node_modules" in src.parts:
            continue
        rel = src.relative_to(TEMPLATE).as_posix().replace("__PACKAGE_PATH__", v["PACKAGE_PATH"])
        dst = app / rel
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix in TEXT or src.name in ("Dockerfile",):
            text = src.read_text(encoding="utf-8")
            for k, val in v.items():
                text = text.replace("{{" + k + "}}", val)
            dst.write_text(text, encoding="utf-8")
        else:
            shutil.copy2(src, dst)
        written += 1
    if log:
        log(f"Applied the project skeleton to app/ ({written} files; package {v['PACKAGE']})")
    return written


def _base_contract():
    import yaml
    return yaml.safe_load((TEMPLATE / "contracts" / "openapi.yaml").read_text(encoding="utf-8"))


def sync_contract(pdir: Path):
    """migration/contracts/openapi.yaml is the source of truth; the app builds from its copy in app/contracts/.
    The skeleton's own endpoints (/api/me) and shared schemas (Problem) are always kept in the copy, so the
    skeleton code keeps compiling whatever the designer's contract contains."""
    import yaml
    src = pdir / "migration" / "contracts" / "openapi.yaml"
    dst = pdir / "app" / "contracts" / "openapi.yaml"
    if not src.exists():
        return False
    try:
        doc = yaml.safe_load(src.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return False  # the structured-file check reports it
    if not isinstance(doc, dict):
        return False
    base = _base_contract()
    doc.setdefault("paths", {})
    for path, item in (base.get("paths") or {}).items():
        doc["paths"].setdefault(path, item)
    comps = doc.setdefault("components", {})
    for section, entries in (base.get("components") or {}).items():
        target = comps.setdefault(section, {})
        for name, val in (entries or {}).items():
            target.setdefault(name, val)
    text = "# Copied by the platform from migration/contracts/openapi.yaml (plus the skeleton's endpoints). Don't edit here.\n" + \
        yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.read_text(encoding="utf-8") != text:
        dst.write_text(text, encoding="utf-8")
        return True
    return False
