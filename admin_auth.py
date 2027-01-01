import os
import time
import hmac
import hashlib
from typing import Dict, List

import jwt
from fastapi import APIRouter, HTTPException, Request, Header, Depends
from pydantic import BaseModel, Field
from jwt import InvalidTokenError

router = APIRouter(prefix="/admin", tags=["Admin Authentication"])

login_attempts: Dict[str, List[float]] = {}
locked_until: Dict[str, float] = {}

class AdminLoginRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=32)

def verify_pin(pin: str) -> bool:
    stored = os.getenv("ADMIN_PIN_HASH", "")
    try:
        algorithm, iterations, salt, expected = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        rounds = int(iterations)
        if rounds < 100000 or rounds > 1000000:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", pin.encode(), bytes.fromhex(salt), rounds
        ).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

@router.post("/login")
def admin_login(data: AdminLoginRequest, request: Request):
    ip = request.client.host if request.client else "unknown"
    now = time.time()

    if locked_until.get(ip, 0) > now:
        raise HTTPException(status_code=429, detail="Too many attempts. Try later.")

    attempts = [t for t in login_attempts.get(ip, []) if now - t < 900]
    login_attempts[ip] = attempts

    if not verify_pin(data.pin):
        attempts.append(now)
        login_attempts[ip] = attempts
        if len(attempts) >= 5:
            locked_until[ip] = now + 900
        raise HTTPException(status_code=401, detail="Invalid Admin PIN")

    login_attempts.pop(ip, None)
    locked_until.pop(ip, None)

    secret = os.getenv("ADMIN_JWT_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Admin authentication not configured")

    issued = int(now)
    token = jwt.encode(
        {
            "sub": "admin",
            "role": "admin",
            "iat": issued,
            "exp": issued + 300
        },
        secret,
        algorithm="HS256"
    )
    return {"access_token": token, "token_type": "bearer", "expires_in": 300}

def verify_admin_token(authorization: str = Header(default="")):
    secret = os.getenv("ADMIN_JWT_SECRET", "")
    if len(secret) < 32 or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Admin authentication required")

    token = authorization[7:].strip()
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        if payload.get("role") != "admin" or payload.get("sub") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
        return payload
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid or expired Admin token")
