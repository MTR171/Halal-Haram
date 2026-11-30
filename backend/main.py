"""FastAPI backend for HalalVerify XAI."""

import os
import sqlite3

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel

from auth import (
    SESSION_COOKIE_NAME,
    create_human_challenge,
    create_session_token,
    get_optional_user,
    require_user,
    verify_human_challenge,
)
from db import authenticate_user, clear_user_history, create_user, get_dashboard_stats, init_db, record_scan
from verifier import verify_barcode, verify_image, verify_ingredients_text

app = FastAPI(
    title="HalalVerify XAI API",
    description="Explainable AI Halal Product & Ingredient Verification Backend",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _on_startup() -> None:
    init_db()


class IngredientsRequest(BaseModel):
    ingredients: str = ""
    text: str = ""


class BarcodeRequest(BaseModel):
    barcode: str


class LoginRequest(BaseModel):
    email: str
    password: str
    challenge_token: str
    human_answer: str
    website: str = ""  # honeypot


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    challenge_token: str
    human_answer: str
    website: str = ""  # honeypot


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "service": "HalalVerify XAI",
        "version": "1.1.0",
    }


@app.get("/api/v1/auth/challenge")
async def get_auth_challenge():
    return create_human_challenge()


@app.post("/api/v1/auth/register")
async def auth_register(payload: RegisterRequest, response: Response):
    if not verify_human_challenge(payload.challenge_token, payload.human_answer, payload.website):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Human verification failed. Please solve the math challenge correctly.",
        )
    if len(payload.name.strip()) < 2 or "@" not in payload.email or len(payload.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide a valid name, email, and password (at least 6 characters).",
        )
    try:
        user = create_user(payload.name, payload.email, payload.password)
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    token = create_session_token(user["email"])
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return {"user": user, "token": token}


@app.post("/api/v1/auth/login")
async def auth_login(payload: LoginRequest, response: Response):
    if not verify_human_challenge(payload.challenge_token, payload.human_answer, payload.website):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Human verification failed. Please solve the math challenge correctly.",
        )
    user = authenticate_user(payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_session_token(user["email"])
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return {"user": user, "token": token}


@app.post("/api/v1/auth/logout")
async def auth_logout(response: Response):
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"status": "logged_out"}


@app.get("/api/v1/auth/me")
async def auth_me(user: dict = Depends(require_user)):
    return {"user": user}


@app.get("/api/v1/dashboard/stats")
async def dashboard_stats(user: dict = Depends(require_user)):
    stats = get_dashboard_stats(user["email"])
    stats["user"] = user
    return stats


@app.delete("/api/v1/dashboard/history")
async def dashboard_clear_history(user: dict = Depends(require_user)):
    deleted = clear_user_history(user["email"])
    return {"deleted": deleted}


@app.post("/api/v1/verify/ingredients")
async def api_verify_ingredients(payload: IngredientsRequest, user: dict | None = Depends(get_optional_user)):
    raw_text = payload.ingredients or payload.text
    result = verify_ingredients_text(raw_text)
    record_scan(
        user_email=user["email"] if user else None,
        mode="ingredients",
        input_preview=raw_text,
        verdict=result["verdict"],
        confidence=result["confidence_score"],
        summary=result["xai_summary"],
    )
    return result


@app.post("/api/v1/verify/barcode")
async def api_verify_barcode(payload: BarcodeRequest, user: dict | None = Depends(get_optional_user)):
    result = await verify_barcode(payload.barcode)
    record_scan(
        user_email=user["email"] if user else None,
        mode="barcode",
        input_preview=payload.barcode,
        verdict=result["verdict"],
        confidence=result["confidence_score"],
        summary=result["xai_summary"],
    )
    return result


@app.post("/api/v1/verify/image")
async def api_verify_image(file: UploadFile = File(...), user: dict | None = Depends(get_optional_user)):
    content = await file.read()
    filename = file.filename or "upload.png"
    result = verify_image(content, filename=filename)
    record_scan(
        user_email=user["email"] if user else None,
        mode="image",
        input_preview=filename,
        verdict=result["verdict"],
        confidence=result["confidence_score"],
        summary=result["xai_summary"],
    )
    return result


# --- UNIFIED WEB & PWA PORTAL MOUNT (NO CORS / NO PING ISSUES) ---
_WEB_PORTAL_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web_portal"))
if os.path.isdir(_WEB_PORTAL_DIR):
    @app.get("/", include_in_schema=False)
    async def _serve_root(user: dict | None = Depends(get_optional_user)):
        if user:
            return RedirectResponse(url="/dashboard", status_code=302)
        return RedirectResponse(url="/login", status_code=302)

    @app.get("/login", include_in_schema=False)
    async def _serve_login_page(user: dict | None = Depends(get_optional_user)):
        if user:
            return RedirectResponse(url="/dashboard", status_code=302)
        return FileResponse(os.path.join(_WEB_PORTAL_DIR, "login.html"))

    @app.get("/dashboard", include_in_schema=False)
    async def _serve_dashboard_page(user: dict | None = Depends(get_optional_user)):
        if not user:
            return RedirectResponse(url="/login", status_code=302)
        return FileResponse(os.path.join(_WEB_PORTAL_DIR, "dashboard.html"))

    @app.get("/scanner", include_in_schema=False)
    async def _serve_scanner_page(user: dict | None = Depends(get_optional_user)):
        if not user:
            return RedirectResponse(url="/login", status_code=302)
        return FileResponse(os.path.join(_WEB_PORTAL_DIR, "index.html"))

    @app.get("/manifest.json", include_in_schema=False)
    async def _serve_manifest():
        return FileResponse(os.path.join(_WEB_PORTAL_DIR, "manifest.json"))

    @app.get("/sw.js", include_in_schema=False)
    async def _serve_sw():
        return FileResponse(os.path.join(_WEB_PORTAL_DIR, "sw.js"), media_type="application/javascript")
