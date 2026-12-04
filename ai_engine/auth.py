"""Optional authentication endpoints (/api/auth/register, /api/auth/login) for VYOM AI."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from dataclasses import dataclass
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException

from ai_engine.schemas import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    AuthUser,
)


@dataclass
class _StoredUser:
    user_id: str
    name: str
    email: str
    salt_hex: str
    password_hash_hex: str


class AuthService:
    """Lightweight in-memory user store with PBKDF2 password hashing & HMAC tokens."""

    def __init__(self, secret_key: str | None = None) -> None:
        self._secret = (
            secret_key or os.getenv("VYOM_AUTH_SECRET", "").strip() or secrets.token_hex(32)
        ).encode("utf-8")
        self._users_by_email: dict[str, _StoredUser] = {}

    def register(self, name: str, email: str, password: str) -> AuthResponse:
        normalized_email = email.strip().lower()
        clean_name = name.strip()
        if "@" not in normalized_email or not clean_name:
            raise HTTPException(status_code=400, detail="Valid name and email are required.")
        if normalized_email in self._users_by_email:
            raise HTTPException(status_code=409, detail="Email is already registered.")

        user_id = f"usr_{uuid.uuid4().hex[:10]}"
        salt = secrets.token_bytes(16)
        pw_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)

        stored = _StoredUser(
            user_id=user_id,
            name=clean_name,
            email=normalized_email,
            salt_hex=salt.hex(),
            password_hash_hex=pw_hash.hex(),
        )
        self._users_by_email[normalized_email] = stored
        return self._build_response(stored)

    def login(self, email: str, password: str) -> AuthResponse:
        normalized_email = email.strip().lower()
        stored = self._users_by_email.get(normalized_email)
        if stored is None:
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        salt = bytes.fromhex(stored.salt_hex)
        candidate_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, 100_000
        ).hex()
        if not hmac.compare_digest(candidate_hash, stored.password_hash_hex):
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        return self._build_response(stored)

    def _build_response(self, stored: _StoredUser) -> AuthResponse:
        token = self._issue_token(stored.user_id, stored.email)
        user = AuthUser(
            id=stored.user_id,
            user_id=stored.user_id,
            name=stored.name,
            email=stored.email,
        )
        return AuthResponse(user=user, access_token=token, token_type="bearer")

    def _issue_token(self, user_id: str, email: str) -> str:
        payload = json.dumps(
            {"sub": user_id, "email": email, "iat": int(time.time())},
            separators=(",", ":"),
        ).encode("utf-8")
        b64_payload = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
        sig = hmac.new(self._secret, b64_payload.encode("ascii"), hashlib.sha256).digest()
        b64_sig = base64.urlsafe_b64encode(sig).rstrip(b"=").decode("ascii")
        return f"{b64_payload}.{b64_sig}"


@lru_cache(maxsize=1)
def get_auth_service() -> AuthService:
    """Return process-wide AuthService singleton (overridable in FastAPI tests)."""
    return AuthService()


auth_router = APIRouter(prefix="/api/auth", tags=["member1-auth"])


@auth_router.post("/register", response_model=AuthResponse)
def register_user(
    payload: AuthRegisterRequest,
    auth: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    """Register a new user and return user metadata with an access token."""
    return auth.register(name=payload.name, email=payload.email, password=payload.password)


@auth_router.post("/login", response_model=AuthResponse)
def login_user(
    payload: AuthLoginRequest,
    auth: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    """Authenticate an existing user and return user metadata with an access token."""
    return auth.login(email=payload.email, password=payload.password)
