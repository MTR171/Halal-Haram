import os
import re
import shutil
import ast

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
MAIN_PY = os.path.join(PROJECT_ROOT, "backend", "main.py")
WEB_DIR = os.path.join(PROJECT_ROOT, "web_portal")

MOUNT_SNIPPET = '''
# --- UNIFIED WEB & PWA PORTAL MOUNT (NO CORS / NO PING ISSUES) ---
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os as _os

_WEB_PORTAL_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "web_portal"))
if _os.path.isdir(_WEB_PORTAL_DIR):
    @app.get("/", include_in_schema=False)
    async def _serve_web_portal():
        return FileResponse(_os.path.join(_WEB_PORTAL_DIR, "index.html"))

    @app.get("/manifest.json", include_in_schema=False)
    async def _serve_manifest():
        return FileResponse(_os.path.join(_WEB_PORTAL_DIR, "manifest.json"))

    @app.get("/sw.js", include_in_schema=False)
    async def _serve_sw():
        return FileResponse(_os.path.join(_WEB_PORTAL_DIR, "sw.js"), media_type="application/javascript")
'''

def main():
    if not os.path.exists(MAIN_PY):
        print(f"[ERROR] Could not find {MAIN_PY}. Make sure this file is inside C:\\halal-product-verification")
        return

    if not os.path.isdir(WEB_DIR):
        print(f"[ERROR] Missing {WEB_DIR} folder. Extract all files from the ZIP into C:\\halal-product-verification")
        return

    bak = MAIN_PY + ".pre_unified.bak"
    if not os.path.exists(bak):
        shutil.copyfile(MAIN_PY, bak)
        print(f"[BACKUP] Saved original main.py -> {bak}")

    with open(MAIN_PY, "r", encoding="utf-8") as f:
        code = f.read()

    # Remove any broken trailing lines from previous manual patches if syntax fails
    try:
        ast.parse(code)
    except SyntaxError:
        print("[REPAIR] Syntax error detected in main.py — restoring clean backup first...")
        if os.path.exists(bak):
            with open(bak, "r", encoding="utf-8") as bf:
                code = bf.read()

    if "_serve_web_portal" not in code:
        code = code.rstrip() + "\n\n" + MOUNT_SNIPPET.strip() + "\n"

    # Validate Python AST before writing
    ast.parse(code)
    with open(MAIN_PY, "w", encoding="utf-8") as f:
        f.write(code)

    print("[SUCCESS] Unified Web + PWA App successfully mounted onto FastAPI!")
    print(" -> Open locally:  http://127.0.0.1:8000/")
    print(" -> API Swagger:   http://127.0.0.1:8000/docs")

if __name__ == "__main__":
    main()
