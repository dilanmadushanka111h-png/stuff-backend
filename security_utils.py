import hmac
import hashlib
import time
import os
from typing import Dict, List
from fastapi import Request, HTTPException, Header

API_SECRET = os.getenv("STUFF_API_SECRET", "STUFF_SECRET_KEY_2026")
USED_NONCES: Dict[str, float] = {}
RATE_LIMIT: Dict[str, List[float]] = {}

def check_rate_limit(client_ip: str):
    now = time.time()
    history = [t for t in RATE_LIMIT.get(client_ip, []) if now - t < 60]
    if len(history) >= 60:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again later.")
    history.append(now)
    RATE_LIMIT[client_ip] = history

async def verify_hmac_signature(
    request: Request,
    x_admin_token: str = Header(default=""),
    x_timestamp: str = Header(default=""),
    x_nonce: str = Header(default=""),
    x_signature: str = Header(default=""),
):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)

    if not x_timestamp or not x_nonce or not x_signature:
        raise HTTPException(status_code=401, detail="Missing security headers")

    try:
        req_ts = int(x_timestamp)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid timestamp")

    now = int(time.time())
    if abs(now - req_ts) > 30:
        raise HTTPException(status_code=401, detail="Request expired (Replay Attack Blocked)")

    for k, exp in list(USED_NONCES.items()):
        if exp < now:
            del USED_NONCES[k]
    if x_nonce in USED_NONCES:
        raise HTTPException(status_code=401, detail="Duplicate nonce (Replay Attack Blocked)")
    USED_NONCES[x_nonce] = now + 60

    raw_body = (await request.body()).decode("utf-8")
    canonical = f"{request.method.upper()}|{request.url.path}|{x_timestamp}|{x_nonce}|{raw_body}"
    expected_sig = hmac.new(
        API_SECRET.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_sig, x_signature):
        raise HTTPException(status_code=403, detail="Invalid HMAC Signature (Tampering Detected)")

