"""Check the tools this machine needs."""
import json
import platform
import re
import shutil
import subprocess
import sys

from .runner import find_claude


def _ver(cmd, pattern=r"(\d+\.\d+(\.\d+)?)"):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=20)
        m = re.search(pattern, (out.stdout or "") + (out.stderr or ""))
        return m.group(1) if m else "found"
    except Exception:
        return "found"


def claude_status():
    exe = find_claude()
    if not exe:
        return {"installed": False}
    info = {"installed": True, "path": exe}
    try:
        v = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
        info["version"] = (v.stdout or "").strip().split(" ")[0]
        s = subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True, timeout=30)
        data = json.loads(s.stdout) if s.stdout.strip().startswith("{") else {}
        info["auth"] = data
        info["logged_in"] = bool(data.get("loggedIn") or data.get("logged_in") or data.get("authenticated"))
    except Exception as e:  # noqa: BLE001
        info["error"] = str(e)
    return info


def test_claude():
    """Send a one-line prompt through the same path agents use."""
    exe = find_claude()
    if not exe:
        return {"ok": False, "message": "Claude Code is not installed."}
    try:
        from .runner import _usage, lean_flags
        # smallest model, no tools: costs almost nothing, and shows the fixed overhead of every agent run
        p = subprocess.run([exe, "-p", "--output-format", "json", "--permission-mode", "dontAsk", "--model", "haiku"]
                           + lean_flags(exe, "", "low"),
                           input="Reply with exactly: OK", capture_output=True, text=True, timeout=120)
        data = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
        ok = not data.get("is_error") and "OK" in str(data.get("result", ""))
        u = _usage(data)
        msg = str(data.get("result") or p.stderr or p.stdout)[:500]
        if not ok:
            return {"ok": False, "message": msg}
        msg = f"Claude answered: {msg}. Fixed overhead per agent turn: about {u['in'] + u['cached']:,} tokens."
        w_ok, w_msg = _test_write(exe)
        b_ok, b_msg = _test_bash(exe)
        return {"ok": w_ok and b_ok, "message": msg + " " + w_msg + " " + b_msg}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)}


def _test_write(exe):
    """Agents write with the same permission rules used here; a company policy that blocks writes shows up now,
    not after a long stage."""
    import tempfile
    from pathlib import Path
    from .runner import _abs_rule, lean_flags
    with tempfile.TemporaryDirectory(prefix="ksbmp-probe-") as d:
        rules = f"Edit(/probe/ok.txt),Edit({_abs_rule(d, 'probe/ok.txt')})"
        (Path(d) / "probe").mkdir()
        p = subprocess.run([exe, "-p", "--output-format", "json", "--permission-mode", "dontAsk", "--model", "haiku",
                            "--allowedTools", rules] + lean_flags(exe, "Write", "low"),
                           input="Use the Write tool to create probe/ok.txt containing the text OK. Then reply DONE.",
                           cwd=d, capture_output=True, text=True, timeout=120)
        if (Path(d) / "probe" / "ok.txt").exists():
            return True, "File writes work."
        data = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
        den = data.get("permission_denials") or []
        why = f"blocked by permissions ({den[0].get('tool_name')})" if den else str(data.get("result") or p.stderr)[:200]
        return False, (f"But a test file write failed: {why}. Agents could not save their outputs. "
                       "Company-managed Claude Code settings may deny writes; run `claude doctor` to see them.")


def _test_bash(exe):
    """The slice developer and build fixer run mvn/npm. Company policy can block commands; find out before a slice."""
    import shutil as _sh
    import tempfile
    from .runner import lean_flags
    probe = "node --version" if _sh.which("node") else ("java -version" if _sh.which("java") else None)
    if not probe:
        return False, "Agents' build commands not tested: install Node.js and a JDK first."
    with tempfile.TemporaryDirectory(prefix="ksbmp-probe-") as d:
        p = subprocess.run([exe, "-p", "--output-format", "json", "--permission-mode", "dontAsk", "--model", "haiku",
                            "--allowedTools", f"Bash({probe})"] + lean_flags(exe, "Bash", "low"),
                           input=f"Run exactly this command with the Bash tool: {probe}\nThen reply with its output only.",
                           cwd=d, capture_output=True, text=True, timeout=120)
    data = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
    den = data.get("permission_denials") or []
    if den:
        return False, (f"But agents may not run commands here (Claude Code blocked `{probe}`). The slice developer can still "
                       "write code and the platform builds it, but the agent can't iterate on build errors itself. Check "
                       "company-managed Claude Code settings (`claude doctor`) for rules that deny Bash.")
    out = str(data.get("result") or "")
    if any(ch.isdigit() for ch in out):
        return True, "Agents can run build commands."
    return False, f"Agents' command test was inconclusive: {out[:200] or p.stderr[:200]}"


def check():
    py = sys.version.split()[0]
    items = [
        {"tool": "Python", "pinned": "3.11 or newer", "found": py, "required": True,
         "ok": tuple(int(x) for x in py.split(".")[:2]) >= (3, 11)},
        {"tool": "Git", "pinned": "2.40 or newer", "found": _ver(["git", "--version"]), "required": True},
    ]
    c = claude_status()
    items.append({"tool": "Claude Code", "pinned": "signed in with your company account",
                  "found": (c.get("version") or "installed") if c.get("installed") else None, "required": True,
                  "ok": bool(c.get("installed") and c.get("logged_in")),
                  "note": None if c.get("logged_in") else ("Run `claude` once and choose your company Claude account." if c.get("installed") else "Install Claude Code, then run `claude` and sign in."),
                  "detail": c.get("auth")})
    items += [
        {"tool": "Docker or Podman", "pinned": "Compose v2", "found": _ver(["docker", "--version"]), "required": False,
         "note": "Needed for Run app and system tests."},
        {"tool": "JDK", "pinned": "21", "found": _ver(["java", "-version"], r'version "?(\d+[\.\d]*)'), "required": False,
         "note": "Needed to build the generated backend outside Docker."},
        {"tool": "Maven", "pinned": "3.9", "found": _ver(["mvn", "-v"]), "required": False},
        {"tool": "Node.js", "pinned": "22 LTS", "found": _ver(["node", "--version"]), "required": False,
         "note": "Needed to build the generated frontend outside Docker."},
    ]
    for it in items:
        if "ok" not in it:
            it["ok"] = bool(it["found"])
    return {"os": f"{platform.system()} {platform.release()}", "items": items,
            "required_ok": all(i["ok"] for i in items if i["required"])}
