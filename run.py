"""Start the KSB Migration Platform: python run.py  (then open http://localhost:8765)"""
import os
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "platform" / "server"))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("KSBMP_PORT", "8765"))
    host = os.environ.get("KSBMP_HOST", "127.0.0.1")  # local only by default
    if os.environ.get("KSBMP_NO_BROWSER") != "1":
        webbrowser.open(f"http://localhost:{port}")
    uvicorn.run("ksbmp.app:app", host=host, port=port, log_level="info")
