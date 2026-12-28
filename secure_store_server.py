import hmac
import hashlib
import time
import json
import os
from typing import List, Optional, Dict
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="STUFF All-in-One Hardened API", docs_url=None, redoc_url=None)
from biometric_auth import router as biometric_router
app.include_router(biometric_router)
from orders_api import router as orders_router
app.include_router(orders_router)

# Must match the API Secret Key configured in the Flutter App
API_SECRET = os.getenv("STUFF_API_SECRET", "STUFF_SECRET_KEY_2026")
DB_FILE = "products_db.json"

# In-memory Replay & Rate-Limit caches
USED_NONCES: Dict[str, float] = {}
RATE_LIMIT: Dict[str, List[float]] = {}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

class ProductVariant(BaseModel):
    weight: str = Field(..., max_length=50)
    price: float = Field(..., ge=0)

class Product(BaseModel):
    id: str = Field(..., max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(..., max_length=120)
    description: str = Field(default="", max_length=1000)
    variants: List[ProductVariant]
    imageBase64: Optional[str] = None

def check_rate_limit(client_ip: str):
    now = time.time()
    history = [t for t in RATE_LIMIT.get(client_ip, []) if now - t < 60]
    if len(history) >= 30:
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

    # 1. Verify Timestamp (30-second Replay Window)
    try:
        req_ts = int(x_timestamp)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid timestamp")

    now = int(time.time())
    if abs(now - req_ts) > 30:
        raise HTTPException(status_code=401, detail="Request expired (Replay Attack Blocked)")

    # 2. Verify Nonce Uniqueness
    for k, exp in list(USED_NONCES.items()):
        if exp < now:
            del USED_NONCES[k]
    if x_nonce in USED_NONCES:
        raise HTTPException(status_code=401, detail="Duplicate nonce (Replay Attack Blocked)")
    USED_NONCES[x_nonce] = now + 60

    # 3. Verify HMAC-SHA256 Signature
    raw_body = (await request.body()).decode("utf-8")
    canonical = f"{request.method.upper()}|{request.url.path}|{x_timestamp}|{x_nonce}|{raw_body}"
    expected_sig = hmac.new(
        API_SECRET.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_sig, x_signature):
        raise HTTPException(status_code=403, detail="Invalid HMAC Signature (Tampering Detected)")

def load_db() -> List[dict]:
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(items: List[dict]):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)

@app.get("/products")
async def get_products(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)
    return load_db()

@app.post("/products", dependencies=[Depends(verify_hmac_signature)])
async def upsert_product(product: Product):
    items = load_db()
    updated = False
    for idx, item in enumerate(items):
        if item["id"] == product.id:
            items[idx] = product.model_dump()
            updated = True
            break
    if not updated:
        items.append(product.model_dump())
    save_db(items)
    return {"status": "secured_and_saved", "id": product.id}

@app.delete("/products/{product_id}", dependencies=[Depends(verify_hmac_signature)])
async def delete_product(product_id: str):
    items = load_db()
    new_items = [i for i in items if i["id"] != product_id]
    save_db(new_items)
    return {"status": "secured_and_deleted", "id": product_id}
