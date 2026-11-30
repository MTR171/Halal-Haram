"""FastAPI backend for HalalVerify XAI."""

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from verifier import verify_barcode, verify_image, verify_ingredients_text

app = FastAPI(
    title="HalalVerify XAI API",
    description="Explainable AI Halal Product & Ingredient Verification Backend",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class IngredientsRequest(BaseModel):
    ingredients: str = ""
    text: str = ""


class BarcodeRequest(BaseModel):
    barcode: str


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "service": "HalalVerify XAI",
        "version": "1.0.0",
    }


@app.post("/api/v1/verify/ingredients")
async def api_verify_ingredients(payload: IngredientsRequest):
    raw_text = payload.ingredients or payload.text
    return verify_ingredients_text(raw_text)


@app.post("/api/v1/verify/barcode")
async def api_verify_barcode(payload: BarcodeRequest):
    return await verify_barcode(payload.barcode)


@app.post("/api/v1/verify/image")
async def api_verify_image(file: UploadFile = File(...)):
    content = await file.read()
    return verify_image(content, filename=file.filename or "upload.png")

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
