"""Admin login. One admin account, set by ADMIN_USERNAME / ADMIN_PASSWORD.

A successful login returns a token "<expiry>.<signature>", signed with a key
that exists only while the API is running (a restart logs everyone out).
"""

import hashlib
import hmac
import os
import secrets
import time

from fastapi import Header, HTTPException, Request

SECRET = secrets.token_bytes(32)
LIFETIME = 8 * 60 * 60  # seconds


def sign(expiry: str) -> str:
    return hmac.new(SECRET, expiry.encode(), hashlib.sha256).hexdigest()


def login(username: str, password: str) -> str:
    expected_user = os.environ.get("ADMIN_USERNAME") or "admin"
    expected_password = os.environ.get("ADMIN_PASSWORD") or "admin123"
    user_ok = hmac.compare_digest(username.encode(), expected_user.encode())
    password_ok = hmac.compare_digest(password.encode(), expected_password.encode())
    if not (user_ok and password_ok):
        time.sleep(1)  # slows down password guessing
        raise HTTPException(401, "Wrong username or password")
    expiry = str(int(time.time()) + LIFETIME)
    return f"{expiry}.{sign(expiry)}"


def require_login(request: Request, authorization: str = Header(default="")) -> None:
    """Applied to every endpoint: reject the request unless it carries a valid
    token. Only the login endpoint itself is open."""
    if request.url.path == "/api/login":
        return
    expiry, _, signature = authorization.removeprefix("Bearer ").partition(".")
    # The signature is checked first, so int() only ever sees a value we signed.
    valid = hmac.compare_digest(signature.encode(), sign(expiry).encode())
    if not valid or int(expiry) < time.time():
        raise HTTPException(401, "Please log in as admin")
