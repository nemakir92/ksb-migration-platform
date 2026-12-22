"""Paths and settings for the platform server."""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
FRAMEWORK_DIR = Path(os.environ.get("KSBMP_FRAMEWORK", REPO_ROOT / "framework"))
DATA_DIR = Path(os.environ.get("KSBMP_DATA", REPO_ROOT / "workspace"))
WEB_DIST = REPO_ROOT / "platform" / "web" / "dist"
PACKAGES_DIR = REPO_ROOT / "platform" / "packages"
PLATFORM_VERSION = "0.2.4"

# Agent output paths that belong to the generated application (app/); everything else goes to migration/.
APP_PREFIXES = ("backend", "frontend", "db", "ci", "deploy", ".github", "RELEASE_NOTES.md", "docker-compose.yml")

DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "projects").mkdir(exist_ok=True)

# Default settings; overridden from the settings table (Platform admin).
DEFAULT_SETTINGS = {
    "org_name": "KSB",
    "platform_name": "Migration Platform",
    "default_theme": "system",
    # claude_code = your own Claude Code login (company subscription); api_key = ANTHROPIC_API_KEY; mock = no LLM (testing)
    "provider": os.environ.get("KSBMP_PROVIDER", "claude_code"),
    "model_override": "",  # e.g. "sonnet" to force one model for every agent
    "effort": "medium",
    "approval_mode": "plan",  # plan: one checkpoint at stage 6; none: fully automatic; every: approve each stage
    "idle_timeout_minutes": "20",
    "stage_timeout_minutes": "60",
}
