import time
import json
import os
import threading
import urllib.request
from typing import List, Optional
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from database import get_conn, init_db
from security_utils import check_rate_limit, verify_hmac_signature

app = FastAPI(title="STUFF All-in-One Hardened API", docs_url=None, redoc_url=None)

@app.on_event("startup")
def startup_event():
    init_db()

from biometric_auth import router as biometric_router
app.include_router(biometric_router)
from admin_auth import router as admin_router
app.include_router(admin_router)
from orders_api import router as orders_router
app.include_router(orders_router)
from app_config_api import router as config_router
app.include_router(config_router)
from download_page import router as download_router
app.include_router(download_router)

DB_FILE = "products_db.json"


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

def load_db() -> List[dict]:
    conn = get_conn()
    if conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT data FROM products;")
                rows = cur.fetchall()
                return [row["data"] for row in rows]
        finally:
            conn.close()
    if not os.path.exists(DB_FILE):
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

@app.get("/health")
async def health_check():
    conn = get_conn()
    db_connected = False
    if conn:
        db_connected = True
        conn.close()
    return {"status": "ok", "postgres_connected": db_connected}

@app.get("/products")
async def get_products(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(client_ip)
    return load_db()

@app.post("/products", dependencies=[Depends(verify_hmac_signature)])
async def upsert_product(product: Product):
    prod_dict = product.model_dump()
    conn = get_conn()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO products (id, data)
                        VALUES (%s, %s::jsonb)
                        ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data;
                        """,
                        (product.id, json.dumps(prod_dict))
                    )
            return {"status": "secured_and_saved", "id": product.id}
        finally:
            conn.close()

    items = load_db()
    updated = False
    for idx, item in enumerate(items):
        if item["id"] == product.id:
            items[idx] = prod_dict
            updated = True
            break
    if not updated:
        items.append(prod_dict)
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
    return {"status": "secured_and_saved", "id": product.id}

@app.delete("/products/{product_id}", dependencies=[Depends(verify_hmac_signature)])
async def delete_product(product_id: str):
    conn = get_conn()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM products WHERE id = %s;", (product_id,))
            return {"status": "secured_and_deleted", "id": product_id}
        finally:
            conn.close()

    items = load_db()
    new_items = [i for i in items if i["id"] != product_id]
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(new_items, f, indent=2)
    return {"status": "secured_and_deleted", "id": product_id}

def _keep_alive_loop():
    host = "stuff-backend"
    domain = "onrender.com"
    target = "https://" + host + "." + domain + "/health"
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(target, timeout=10)
        except Exception:
            pass

threading.Thread(target=_keep_alive_loop, daemon=True).start()
