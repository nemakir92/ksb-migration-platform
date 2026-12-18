"""The platform builds and tests the generated app itself after build stages.

Agents may not be allowed to run commands (company policy, permission rules), and an agent's own report is not
proof. A real build gives the coordinator a verified result and the exact errors to send back to the developers.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

TIMEOUT = 25 * 60  # the first Maven build downloads dependencies
# signs that the machine can't download dependencies: a person must fix network/proxy settings, not the agents
ENV_SIGNS = ("could not be resolved", "Could not transfer artifact", "PKIX path building failed", "UnknownHostException",
             "Connection refused", "ECONNREFUSED", "ENOTFOUND", "ETIMEDOUT", "self signed certificate",
             "SELF_SIGNED_CERT", "unable to get local issuer certificate", "407 Proxy Authentication",
             "Could not find a valid Docker environment")
DOCKER_HINT = ("The integration tests use Testcontainers, which needs Docker. Install Docker Desktop and turn on its WSL "
               "integration for your distribution (Settings → Resources → WSL integration), check `docker ps` works in "
               "WSL, then press Run again.")
ENV_HINT = ("The machine can't download build dependencies (Maven Central / npm registry). If you are behind the KSB "
            "proxy, configure it for Maven (~/.m2/settings.xml <proxies>) and npm (npm config set proxy ...), and add the "
            "company root certificate if TLS fails. Then press Run again.")


ERROR_PATTERNS = [
    re.compile(r"error TS\d+"),                       # TypeScript
    re.compile(r"\.(java|kt):\[\d+,\d+\]"),          # javac via Maven: File.java:[12,5]
    re.compile(r"^\s*(symbol|location):"),            # javac detail lines
    re.compile(r"✘ \[ERROR\]|^\s*\[vite\].*error|error during build", re.I),  # esbuild / Vite
    re.compile(r"Could not resolve|Failed to resolve import|is not exported by"),
    re.compile(r"^npm (ERR!|error) (?!A complete log|code |path |errno|command |Lifecycle script)"),
    re.compile(r"Tests run:.*(Failures: [1-9]|Errors: [1-9])|<<< (FAILURE|ERROR)!"),  # Surefire / Failsafe
    re.compile(r"^\s*(FAIL|×|✗) |AssertionError|Expected:|Received:"),  # Vitest / Jest
    re.compile(r"\b(YAML|JSON|Syntax|Type|Reference|Parse)\w*(Exception|Error)\b"),  # tool/runtime exceptions
    re.compile(r"^\s*(Error|error|ERROR):\s"),
    re.compile(r"^\s*line: \d+,?$|^\s*(at line \d+|line \d+, column \d+)"),
    re.compile(r"npm (ERR!|error) (code E|`npm ci` can only|Missing:|Invalid:|notarget|ERESOLVE|peer)", re.I),
    re.compile(r"failed to solve:|ERROR \[[^\]]+\]|exit code: [1-9]"),  # docker build
    re.compile(r"\[ERROR\] (?!To see the full|Re-run Maven|For more information|\[Help|-> \[Help|$|Failed to execute goal)"),
]


def first_errors(text, limit=25):
    """The lines that say what is actually wrong; build tools print a lot of noise around them."""
    # skip echoed source text (e.g. a JS string dump of a file: '...\n' +)
    lines = [l for l in text.splitlines() if not re.match(r"""^\s*['"].*\\n['"]\s*\+?,?$""", l)]
    noise = re.compile(r"npm (ERR!|error) (Usage:|Clean install|npm ci|aliases|Run \"npm help|Options:|\[|\s*$)")
    hits = [l.rstrip() for l in lines if any(p.search(l) for p in ERROR_PATTERNS) and not noise.search(l)]
    hits.sort(key=lambda l: 1 if re.search(r"npm (ERR!|error) code ", l) else 0)  # explanation before the bare code
    seen, out = set(), []
    for l in hits:
        if l not in seen:
            seen.add(l)
            out.append(l)
    return out[:limit] or [l for l in lines if l.strip()][-limit:]


def _npm_scripts(fe):
    try:
        return (json.loads((fe / "package.json").read_text(encoding="utf-8")) or {}).get("scripts") or {}
    except Exception:  # noqa: BLE001
        return {}


def _frontend(npm, fe, app, steps):
    # Strict install, exactly as Docker and CI do it: npm ci fails when package.json and the lockfile disagree,
    # so that is caught here (and repaired by the build fixer) instead of in "Run app" or CI.
    cmd = "ci" if (fe / "package-lock.json").exists() else "install"
    steps.append(("frontend install", [npm, "--prefix", str(fe), cmd, "--no-audit", "--no-fund"], app))
    scripts = _npm_scripts(fe)
    gen = next((n for n in ("generate:api", "generate", "codegen") if n in scripts), None)
    if gen and "prebuild" not in scripts:  # generated API types must exist before type-checking
        steps.append((f"frontend {gen}", [npm, "--prefix", str(fe), "run", gen], app))
    steps.append(("frontend build", [npm, "--prefix", str(fe), "run", "build"], app))


def _steps(stage, app, skip_backend=False):
    """Stage 8 (verify): the full build and all tests, backend and frontend."""
    be, fe = app / "backend", app / "frontend"
    steps = []
    if (be / "pom.xml").exists() and not skip_backend:
        wrapper = be / ("mvnw.cmd" if os.name == "nt" else "mvnw")
        mvn = [str(wrapper)] if wrapper.exists() else ([shutil.which("mvn")] if shutil.which("mvn") else None)
        if mvn:
            steps.append(("backend build and tests", mvn + ["-B", "-f", str(be / "pom.xml"), "verify"], app))
    npm = shutil.which("npm") if (fe / "package.json").exists() else None
    if npm:
        _frontend(npm, fe, app, steps)
        steps.append(("frontend tests", [npm, "--prefix", str(fe), "test", "--if-present"], app))
    return steps


def verify(stage, pdir, log, log_file):
    """Returns (ok, summary). ok is None when there was nothing to build."""
    app = Path(pdir) / "app"
    steps = _steps(int(stage), app, skip_backend=os.environ.get("KSBMP_SKIP_BACKEND_BUILD") == "1")
    if not steps:
        return None, "nothing to build yet"
    env = dict(os.environ, CI="true")  # test runners run once instead of watching
    with open(log_file, "w", encoding="utf-8") as out:
        for name, cmd, cwd in steps:
            log(f"Platform build: {name} …")
            out.write(f"\n===== {name}: {' '.join(cmd)}\n")
            out.flush()
            try:
                p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                log(f"Platform build: {name} timed out")
                return False, f"{name} timed out after {TIMEOUT // 60} minutes"
            out.write(p.stdout + p.stderr)
            if p.returncode != 0:
                text = p.stdout + p.stderr
                sign = next((x for x in ENV_SIGNS if x.lower() in text.lower()), None)
                if sign:
                    log(f"Platform build: {name} could not download dependencies ({sign})")
                    hint = DOCKER_HINT if "Docker" in sign else ENV_HINT
                    return False, f"ENVIRONMENT: {hint} ({name}: '{sign}'; full output: {log_file})"
                errs = first_errors(text)
                log(f"Platform build: {name} FAILED (full output: {log_file})")
                for l in errs[:8]:
                    log("  " + l[:300])
                return False, f"{name} failed: {errs[0][:200]}\nFull output: {log_file}\n" + "\n".join(errs)
            log(f"Platform build: {name} passed")
    return True, "; ".join(n for n, _, _ in steps) + " passed"
