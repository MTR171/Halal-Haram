"""FastAPI backend for HalalVerify XAI."""

import csv
import io
import json
import os
import sqlite3

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel

from auth import (
    SESSION_COOKIE_NAME,
    create_human_challenge,
    create_session_token,
    get_optional_user,
    require_user,
    verify_human_challenge,
)
from db import (
    USE_POSTGRES,
    authenticate_user,
    clear_user_history,
    create_user,
    get_catalog_count,
    get_dashboard_stats,
    get_scan_detail,
    import_products_bulk,
    init_db,
    record_scan,
    upsert_product,
)
from verifier import verify_barcode, verify_batch_items, verify_image, verify_ingredients_text

app = FastAPI(
    title="HalalVerify XAI API",
    description="Explainable AI Halal Product & Ingredient Verification Backend",
    version="1.2.0",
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


class ProductSubmitRequest(BaseModel):
    barcode: str
    product_name: str
    brand: str = ""
    ingredients_text: str


class LoginRequest(BaseModel):
    email: str
    password: str
    challenge_token: str
    human_answer: str
    website: str = ""


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    challenge_token: str
    human_answer: str
    website: str = ""


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "service": "HalalVerify XAI",
        "version": "1.2.0",
        "storage_backend": "postgresql" if USE_POSTGRES else "sqlite",
        "catalog_products": get_catalog_count(),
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
    except Exception as exc:
        if "IntegrityError" in type(exc).__name__ or "unique" in str(exc).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        raise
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


@app.get("/api/v1/dashboard/history/{scan_id}")
async def dashboard_history_detail(scan_id: int, user: dict = Depends(require_user)):
    row = get_scan_detail(scan_id, user["email"])
    if not row:
        raise HTTPException(status_code=404, detail="Scan record not found.")
    raw_details = row.pop("details_json", None)
    try:
        row["details"] = json.loads(raw_details) if raw_details else {}
    except Exception:
        row["details"] = {}
    return row


@app.get("/api/v1/dashboard/export.csv")
async def dashboard_export_csv(user: dict = Depends(require_user)):
    stats = get_dashboard_stats(user["email"], limit=10000)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "mode", "input_preview", "verdict", "confidence", "summary", "created_at"])
    for row in stats["history"]:
        writer.writerow([
            row["id"],
            row["mode"],
            row["input_preview"],
            row["verdict"],
            row["confidence"],
            row["summary"],
            row["created_at"],
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=halalverify_dataset.csv"},
    )


@app.post("/api/v1/products/submit")
async def submit_product(payload: ProductSubmitRequest, user: dict = Depends(require_user)):
    if not payload.barcode.strip() or not payload.ingredients_text.strip():
        raise HTTPException(status_code=400, detail="Barcode and ingredients_text are required.")
    upsert_product(
        barcode=payload.barcode,
        product_name=payload.product_name or f"Product {payload.barcode}",
        ingredients_text=payload.ingredients_text,
        brand=payload.brand,
        source=f"user:{user['email']}",
    )
    result = verify_ingredients_text(payload.ingredients_text)
    result["extracted_text"] = payload.ingredients_text
    result["source"] = "local_catalog (saved)"
    record_scan(
        user_email=user["email"],
        mode="barcode",
        input_preview=f"{payload.barcode} ({payload.product_name})",
        verdict=result["verdict"],
        confidence=result["confidence_score"],
        summary=result["xai_summary"],
    )
    return result


@app.post("/api/v1/products/import-csv")
async def import_products_csv(file: UploadFile = File(...), user: dict = Depends(require_user)):
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    rows = []
    for r in reader:
        bc = r.get("barcode") or r.get("code") or ""
        name = r.get("product_name") or r.get("name") or f"Product {bc}"
        brand = r.get("brand") or r.get("brands") or ""
        ing = r.get("ingredients_text") or r.get("ingredients") or ""
        if bc.strip() and ing.strip():
            rows.append((bc, name, brand, ing, f"csv:{user['email']}"))
    imported = import_products_bulk(rows)
    return {"imported": imported, "catalog_products": get_catalog_count()}


@app.post("/api/v1/verify/batch")
async def api_verify_batch(file: UploadFile = File(...), user: dict | None = Depends(get_optional_user)):
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    items = [dict(r) for r in reader]
    if not items:
        # Fallback: treat each non-empty line as an ingredient list
        items = [{"product_name": f"Line #{i+1}", "ingredients_text": ln} for i, ln in enumerate(raw.splitlines()) if ln.strip()]
    batch = verify_batch_items(items)
    if user:
        record_scan(
            user_email=user["email"],
            mode="batch_csv",
            input_preview=f"{file.filename or 'batch.csv'} ({batch['total_processed']} rows)",
            verdict="HARAM" if batch["summary"]["HARAM"] > 0 else ("MUSHBOOH" if batch["summary"]["MUSHBOOH"] > 0 else "HALAL"),
            confidence=0.95,
            summary=f"Batch processed {batch['total_processed']} rows: {batch['summary']}",
            details_json=json.dumps(batch),
        )
    return batch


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
        details_json=json.dumps({"full_input": raw_text, "token_attributions": result.get("token_attributions", [])}),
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
        details_json=json.dumps({
            "barcode": payload.barcode,
            "product_name": result.get("product_name", ""),
            "extracted_text": result.get("extracted_text", ""),
            "token_attributions": result.get("token_attributions", []),
        }),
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
        details_json=json.dumps({
            "filename": filename,
            "extracted_text": result.get("extracted_text", ""),
            "token_attributions": result.get("token_attributions", []),
        }),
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
