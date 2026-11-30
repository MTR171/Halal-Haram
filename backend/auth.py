"""Authentication, signed session tokens, and human verification challenges."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Cookie, Header, HTTPException, status

from db import get_user_by_email

SECRET_KEY = os.environ.get("HALALVERIFY_SECRET", "halalverify-xai-dev-secret-change-in-prod").encode("utf-8")
SESSION_COOKIE_NAME = "hv_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days
CHALLENGE_TTL_SECONDS = 300  # 5 minutes


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(token: str) -> bytes:
    padding = "=" * (-len(token) % 4)
    return base64.urlsafe_b64decode(token + padding)


def _sign_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    encoded = _b64encode(raw)
    sig = hmac.new(SECRET_KEY, encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64encode(sig)}"


def _verify_payload(token: str) -> dict[str, Any] | None:
    try:
        encoded, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(SECRET_KEY, encoded.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64encode(expected_sig), sig_b64):
            return None
        data = json.loads(_b64decode(encoded).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def create_human_challenge() -> dict[str, Any]:
    """Generate a signed math + visual human verification challenge."""
    a = secrets.randbelow(15) + 3
    b = secrets.randbelow(12) + 2
    op = secrets.choice(["+", "-"])
    if op == "-" and a < b:
        a, b = b, a
    answer = a + b if op == "+" else a - b
    question = f"{a} {op} {b} = ?"

    token = _sign_payload(
        {
            "type": "human_challenge",
            "ans": str(answer),
            "nonce": secrets.token_hex(6),
            "exp": int(time.time()) + CHALLENGE_TTL_SECONDS,
        }
    )
    return {
        "challenge_token": token,
        "question": question,
        "expires_in": CHALLENGE_TTL_SECONDS,
    }


def verify_human_challenge(challenge_token: str, user_answer: str, honeypot: str = "") -> bool:
    if honeypot and honeypot.strip():
        return False
    data = _verify_payload(challenge_token or "")
    if not data or data.get("type") != "human_challenge":
        return False
    return secrets.compare_digest(str(data.get("ans", "")).strip(), str(user_answer or "").strip())


def create_session_token(email: str) -> str:
    return _sign_payload(
        {
            "type": "session",
            "sub": email.strip().lower(),
            "exp": int(time.time()) + SESSION_TTL_SECONDS,
        }
    )


def get_optional_user(
    hv_session: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> dict[str, Any] | None:
    token = hv_session
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    data = _verify_payload(token)
    if not data or data.get("type") != "session":
        return None
    return get_user_by_email(data.get("sub", ""))


def require_user(
    hv_session: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    user = get_optional_user(hv_session=hv_session, authorization=authorization)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    return user
