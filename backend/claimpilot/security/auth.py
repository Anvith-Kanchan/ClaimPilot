"""Password hashing (PBKDF2-HMAC-SHA256), JWT (HS256), and RBAC enforcement."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Iterable

from claimpilot.domain.enums import UserRole
from claimpilot.domain.exceptions import AuthenticationError, AuthorizationError

PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_s, salt, digest_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    email: str
    role: UserRole
    full_name: str
    preferred_language: str = "en"


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: UserRole | str,
    full_name: str,
    preferred_language: str,
    secret: str,
    expiry_minutes: int = 480,
) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "role": role.value if isinstance(role, UserRole) else str(role),
        "full_name": full_name,
        "lang": preferred_language,
        "iat": now,
        "exp": now + expiry_minutes * 60,
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str, secret: str) -> AuthContext:
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthenticationError("Malformed authentication token.")
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(s_b64)
    except Exception as exc:
        raise AuthenticationError("Invalid token signature encoding.") from exc
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise AuthenticationError("Invalid token signature.")
    try:
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    except Exception as exc:
        raise AuthenticationError("Invalid token payload.") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise AuthenticationError("Authentication token has expired.")
    try:
        role = UserRole(payload["role"])
    except Exception as exc:
        raise AuthenticationError("Invalid user role in token.") from exc
    return AuthContext(
        user_id=str(payload["sub"]),
        email=str(payload["email"]),
        role=role,
        full_name=str(payload.get("full_name", "")),
        preferred_language=str(payload.get("lang", "en")),
    )


def require_roles(auth: AuthContext, allowed_roles: Iterable[UserRole]) -> None:
    allowed = set(allowed_roles)
    if auth.role not in allowed:
        raise AuthorizationError(
            f"Role '{auth.role.value}' is not authorized for this action.",
            details={"required_roles": sorted(r.value for r in allowed)},
        )
