"""Persistent database layer (PostgreSQL via DATABASE_URL in production, SQLite locally)."""

import hashlib
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_data.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

USE_POSTGRES = bool(DATABASE_URL)


@contextmanager
def _get_conn() -> Iterator[Any]:
    if USE_POSTGRES:
        import psycopg2
        import psycopg2.extras

        conn = psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _q(sql: str) -> str:
    """Adapt SQLite '?' placeholders to PostgreSQL '%s' when running on Postgres."""
    return sql.replace("?", "%s") if USE_POSTGRES else sql


def _fetchone(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    cur = conn.cursor()
    cur.execute(_q(sql), params)
    row = cur.fetchone()
    return dict(row) if row else None


def _fetchall(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    cur = conn.cursor()
    cur.execute(_q(sql), params)
    return [dict(r) for r in cur.fetchall()]


def _execute(conn: Any, sql: str, params: tuple[Any, ...] = ()) -> int:
    cur = conn.cursor()
    cur.execute(_q(sql), params)
    return cur.rowcount


def hash_password(password: str, salt: str | None = None) -> str:
    use_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt.encode("utf-8"), 100_000)
    return f"{use_salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, _ = stored_hash.split("$", 1)
    except ValueError:
        return False
    expected = hash_password(password, salt=salt)
    return secrets.compare_digest(expected, stored_hash)


def init_db() -> None:
    pk_def = "SERIAL PRIMARY KEY" if USE_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with _get_conn() as conn:
        _execute(
            conn,
            f"""
            CREATE TABLE IF NOT EXISTS users (
                id {pk_def},
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL
            )
            """,
        )
        _execute(
            conn,
            f"""
            CREATE TABLE IF NOT EXISTS scan_history (
                id {pk_def},
                user_email TEXT,
                mode TEXT NOT NULL,
                input_preview TEXT NOT NULL,
                verdict TEXT NOT NULL,
                confidence REAL NOT NULL,
                summary TEXT NOT NULL,
                details_json TEXT,
                created_at TEXT NOT NULL
            )
            """,
        )
        _execute(
            conn,
            """
            CREATE TABLE IF NOT EXISTS products_catalog (
                barcode TEXT PRIMARY KEY,
                product_name TEXT NOT NULL,
                brand TEXT NOT NULL DEFAULT '',
                ingredients_text TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'local',
                created_at TEXT NOT NULL
            )
            """,
        )
        _execute(conn, "CREATE INDEX IF NOT EXISTS idx_scan_user ON scan_history(user_email, id DESC)")

        # Safe migration for existing SQLite/Postgres tables
        if USE_POSTGRES:
            _execute(conn, "ALTER TABLE scan_history ADD COLUMN IF NOT EXISTS details_json TEXT")
        else:
            cols = [r["name"] for r in _fetchall(conn, "PRAGMA table_info(scan_history)")]
            if "details_json" not in cols:
                _execute(conn, "ALTER TABLE scan_history ADD COLUMN details_json TEXT")

        now = datetime.now(timezone.utc).isoformat()
        demo_email = "demo@halalverify.ai"
        row = _fetchone(conn, "SELECT id FROM users WHERE email = ?", (demo_email,))
        if not row:
            _execute(
                conn,
                "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                ("Demo Reviewer", demo_email, hash_password("halal1234"), "admin", now),
            )
            samples = [
                ("ingredients", "Wheat Flour, Palm Oil, Sugar, Soy Lecithin (E322)", "HALAL", 0.964, "All detected ingredients and E-numbers are plant-based, mineral, or Halal-compliant."),
                ("barcode", "4902430123456 (Fruit Gummy Bears)", "HARAM", 0.991, "[Fruit Gummy Bears] Prohibited (Haram) ingredient(s) detected: Gelatin (E441), Carmine / Cochineal (E120)."),
                ("ingredients", "Enriched Wheat Flour, Whey Powder, L-Cysteine (E920)", "MUSHBOOH", 0.885, "Doubtful (Mushbooh) ingredient(s) require Halal source certification: L-Cysteine (E920), Whey / Rennet / Animal Enzymes."),
            ]
            for mode, preview, verdict, conf, summary in samples:
                _execute(
                    conn,
                    "INSERT INTO scan_history (user_email, mode, input_preview, verdict, confidence, summary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (demo_email, mode, preview, verdict, conf, summary, now),
                )

        seed_products = [
            ("8901058851234", "Classic Wheat Crackers", "SampleBrand", "Wheat Flour, Palm Oil, Sugar, Iodized Salt, Raising Agents (E500, E503), Soy Lecithin (E322)", "seed"),
            ("4902430123456", "Fruit Gummy Bears", "SampleBrand", "Glucose Syrup, Sugar, Water, Bovine/Porcine Gelatin (E441), Citric Acid (E330), Carmine (E120)", "seed"),
            ("8941100300015", "Bangladeshi Spiced Potato Crackers", "LocalSnacks", "Potato Flakes, Palm Oil, Wheat Flour, Iodized Salt, Spices, Citric Acid (E330)", "seed"),
            ("3017620422003", "Nutella Hazelnut Spread", "Ferrero", "Sugar, Palm Oil, Hazelnuts, Skim Milk Powder, Fat-Reduced Cocoa, Soy Lecithin (E322), Vanillin", "seed"),
        ]
        for bc, pname, brand, ing, src in seed_products:
            _execute(
                conn,
                """
                INSERT INTO products_catalog (barcode, product_name, brand, ingredients_text, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (barcode) DO NOTHING
                """,
                (bc, pname, brand, ing, src, now),
            )


def create_user(name: str, email: str, password: str) -> dict[str, Any]:
    clean_email = email.strip().lower()
    now = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        _execute(
            conn,
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (name.strip(), clean_email, hash_password(password), "user", now),
        )
        row = _fetchone(conn, "SELECT id, name, email, role, created_at FROM users WHERE email = ?", (clean_email,))
        return row or {}


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    clean_email = email.strip().lower()
    with _get_conn() as conn:
        row = _fetchone(conn, "SELECT * FROM users WHERE email = ?", (clean_email,))
        if not row or not verify_password(password, row["password_hash"]):
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "role": row["role"],
            "created_at": row["created_at"],
        }


def get_user_by_email(email: str) -> dict[str, Any] | None:
    with _get_conn() as conn:
        return _fetchone(conn, "SELECT id, name, email, role, created_at FROM users WHERE email = ?", (email.strip().lower(),))


def get_product_by_barcode(barcode: str) -> dict[str, Any] | None:
    with _get_conn() as conn:
        return _fetchone(
            conn,
            "SELECT barcode, product_name, brand, ingredients_text, source, created_at FROM products_catalog WHERE barcode = ?",
            (barcode.strip(),),
        )


def upsert_product(
    barcode: str,
    product_name: str,
    ingredients_text: str,
    brand: str = "",
    source: str = "crowdsourced",
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _get_conn() as conn:
        _execute(
            conn,
            """
            INSERT INTO products_catalog (barcode, product_name, brand, ingredients_text, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(barcode) DO UPDATE SET
                product_name = excluded.product_name,
                brand = excluded.brand,
                ingredients_text = excluded.ingredients_text,
                source = excluded.source
            """,
            (barcode.strip(), product_name.strip(), brand.strip(), ingredients_text.strip(), source, now),
        )


def import_products_bulk(rows: list[tuple[str, str, str, str, str]]) -> int:
    """Bulk upsert (barcode, product_name, brand, ingredients_text, source) in one transaction."""
    now = datetime.now(timezone.utc).isoformat()
    payload = [(b.strip(), n.strip(), br.strip(), i.strip(), s, now) for b, n, br, i, s in rows if b.strip() and i.strip()]
    if not payload:
        return 0
    sql = _q(
        """
        INSERT INTO products_catalog (barcode, product_name, brand, ingredients_text, source, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(barcode) DO UPDATE SET
            product_name = excluded.product_name,
            brand = excluded.brand,
            ingredients_text = excluded.ingredients_text,
            source = excluded.source
        """
    )
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.executemany(sql, payload)
    return len(payload)


def get_catalog_count() -> int:
    with _get_conn() as conn:
        row = _fetchone(conn, "SELECT COUNT(*) AS cnt FROM products_catalog")
        return int(row["cnt"]) if row else 0


def record_scan(
    user_email: str | None,
    mode: str,
    input_preview: str,
    verdict: str,
    confidence: float,
    summary: str,
    details_json: str | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    preview = (input_preview or "").strip()[:140] or "(empty input)"
    with _get_conn() as conn:
        _execute(
            conn,
            "INSERT INTO scan_history (user_email, mode, input_preview, verdict, confidence, summary, details_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_email, mode, preview, verdict.upper(), float(confidence), summary, details_json, now),
        )


def get_dashboard_stats(user_email: str, limit: int = 100) -> dict[str, Any]:
    with _get_conn() as conn:
        history = _fetchall(
            conn,
            """
            SELECT id, mode, input_preview, verdict, confidence, summary, created_at
            FROM scan_history
            WHERE user_email = ? OR user_email IS NULL
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_email, limit),
        )

        total = len(history)
        halal = sum(1 for r in history if "HALAL" in r["verdict"] and "HARAM" not in r["verdict"])
        haram = sum(1 for r in history if "HARAM" in r["verdict"])
        mushbooh = total - halal - haram

        return {
            "total_scans": total,
            "halal_count": halal,
            "mushbooh_count": mushbooh,
            "haram_count": haram,
            "catalog_count": get_catalog_count(),
            "storage_backend": "postgresql" if USE_POSTGRES else "sqlite",
            "history": history,
        }


def get_scan_detail(scan_id: int, user_email: str) -> dict[str, Any] | None:
    with _get_conn() as conn:
        return _fetchone(
            conn,
            """
            SELECT id, mode, input_preview, verdict, confidence, summary, details_json, created_at
            FROM scan_history
            WHERE id = ? AND (user_email = ? OR user_email IS NULL)
            """,
            (scan_id, user_email),
        )


def clear_user_history(user_email: str) -> int:
    with _get_conn() as conn:
        return _execute(conn, "DELETE FROM scan_history WHERE user_email = ?", (user_email,))
