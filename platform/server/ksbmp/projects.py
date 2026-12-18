"""Project workspaces: upload, safe unpacking, stage 0 extraction, file access."""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path

from . import db
from .config import APP_PREFIXES, DATA_DIR, PACKAGES_DIR

_spec = importlib.util.spec_from_file_location("mendix_extract", PACKAGES_DIR / "mendix_extractor" / "extract.py")
mendix_extract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mendix_extract)


def project_dir(pid: str) -> Path:
    if not re.fullmatch(r"[a-z0-9-]{3,64}", pid):
        raise ValueError("bad project id")
    return DATA_DIR / "projects" / pid


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "project"
    return f"{s}-{uuid.uuid4().hex[:6]}"


def map_path(rel: str) -> str:
    """Map an agent-relative path (docs/x.md, backend/**) to the project layout (migration/..., app/...)."""
    rel = rel.lstrip("/")
    head = rel.split("/")[0]
    return ("app/" if head in APP_PREFIXES else "migration/") + rel


def safe_unzip(archive: Path, dest: Path):
    """Unpack an .mpk without allowing paths outside dest (zip slip)."""
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(root)):
                raise ValueError(f"unsafe path in archive: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out)


def git(cwd: Path, *args):
    if shutil.which("git") is None:
        return None
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    except Exception:
        return None


def create_project(name: str, upload_path: Path) -> str:
    pid = slug(name)
    pdir = project_dir(pid)
    for sub in ("source", "migration", "app", "logs"):
        (pdir / sub).mkdir(parents=True, exist_ok=True)
    stored = pdir / "source" / "upload.mpk"
    shutil.move(str(upload_path), stored)
    db.exec_("INSERT INTO projects(id, name, created_at, source_file) VALUES(?,?,?,?)", pid, name, db.now(), stored.name)
    for sub in ("migration", "app"):
        if git(pdir / sub, "init", "-q") is not None:
            git(pdir / sub, "config", "user.email", "agents@migration-platform.local")
            git(pdir / sub, "config", "user.name", "Migration Platform")
    ensure_app_gitignore(pdir / "app")
    return pid


def run_extraction(pid: str, log):
    """Stage 0: unpack the .mpk and extract the model. Deterministic, no LLM."""
    pdir = project_dir(pid)
    unpacked = pdir / "source" / "unpacked"
    if unpacked.exists():
        shutil.rmtree(unpacked)
    log("Unpacking .mpk")
    safe_unzip(pdir / "source" / "upload.mpk", unpacked)
    mprs = list(unpacked.glob("*.mpr"))
    if not mprs:
        raise ValueError("no .mpr file found in the package")
    mpr = mprs[0]
    con = __import__("sqlite3").connect(mpr.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        ver = con.execute("SELECT _ProductVersion FROM _MetaData").fetchone()[0]
    except Exception:
        ver = "unknown"
    con.close()
    db.exec_("UPDATE projects SET mendix_version=? WHERE id=?", ver, pid)
    log(f"Mendix {ver}: extracting {mpr.name}")
    out = pdir / "migration"
    for d in ("ir", ".raw-ir"):
        if (out / d).exists():
            shutil.rmtree(out / d)
    mendix_extract.main(str(mpr), str(out))
    (out / ".gitignore").write_text(".raw-ir/\n", encoding="utf-8")  # derived from the .mpk; large
    n = sum(1 for _ in (out / "ir").rglob("*.yaml"))
    kb = sum(f.stat().st_size for f in (out / "ir").rglob("*") if f.is_file()) // 1024
    log(f"Wrote ir/OVERVIEW.md, {n} compact model files ({kb} KB) and inventory.yaml")
    return (f"Extracted Mendix {ver}: {n} model files for your own modules ({kb} KB, compacted for agents), "
            "a one-page ir/OVERVIEW.md, and an inventory of all modules.")


# build output and installed dependencies: never outputs, never committed, never hashed
IGNORED_DIRS = {"node_modules", "target", "dist", "build", ".vite", "coverage", ".gradle", "__pycache__", ".turbo", ".next"}
APP_GITIGNORE = "\n".join(["node_modules/", "target/", "dist/", "build/", ".vite/", "coverage/", ".gradle/",
                            "__pycache__/", "*.log", ".env", ".env.*", ""])


def ensure_app_gitignore(app_dir: Path):
    """Keep dependencies and build output out of the app's git history (they are huge and regenerated)."""
    gi = app_dir / ".gitignore"
    have = gi.read_text(encoding="utf-8") if gi.exists() else ""
    missing = [l for l in APP_GITIGNORE.splitlines() if l and l not in have.splitlines()]
    if missing:
        gi.write_text(have + ("" if not have or have.endswith("\n") else "\n") + "\n".join(missing) + "\n", encoding="utf-8")
    if (app_dir / ".git").exists():  # untrack anything committed before the ignore rules existed
        for d in ("frontend/node_modules", "frontend/dist", "backend/target", "node_modules", "target", "dist"):
            git(app_dir, "rm", "-r", "-q", "--cached", "--ignore-unmatch", d)


def list_files(pid: str, patterns):
    """Files in the project matching agent-relative glob patterns."""
    pdir = project_dir(pid)
    found = []
    for pat in patterns:
        mapped = map_path(pat)
        base = pdir / mapped.split("*")[0].rstrip("/") if "*" in mapped else pdir / mapped
        if "*" not in mapped:
            if base.is_file():
                found.append(base)
            elif base.is_dir():
                found += [p for p in _walk(base)]
            continue
        root = pdir / mapped.split("*")[0].rstrip("/")
        rel_pat = mapped[len(mapped.split("*")[0].rstrip("/")):].lstrip("/")
        if root.is_dir() and rel_pat in ("**", "**/*"):
            found += list(_walk(root))  # skips node_modules etc. instead of globbing through them
        else:
            found += [p for p in pdir.glob(mapped) if p.is_file() and not IGNORED_DIRS.intersection(p.parts)]
    seen, out = set(), []
    for p in found:
        if p not in seen and ".git" not in p.parts and not IGNORED_DIRS.intersection(p.parts):
            seen.add(p)
            out.append(p)
    return out


def _walk(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and d != ".git"]
        for f in filenames:
            yield Path(dirpath) / f


def content_hash(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(str(p).encode())
        h.update(p.read_bytes())
    return "sha256:" + h.hexdigest()[:16]


def read_file(pid: str, rel: str, limit=200_000):
    pdir = project_dir(pid).resolve()
    target = (pdir / rel).resolve()
    if not str(target).startswith(str(pdir)) or "source" in target.relative_to(pdir).parts[:1]:
        raise ValueError("path not allowed")
    data = target.read_bytes()[:limit]
    return data.decode("utf-8", errors="replace")


def tree(pid: str, sub: str):
    pdir = project_dir(pid)
    base = pdir / sub
    if not base.exists():
        return []
    return sorted(str(p.relative_to(pdir)) for p in base.rglob("*") if p.is_file() and ".git" not in p.parts)
