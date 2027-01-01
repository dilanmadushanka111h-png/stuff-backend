import json
import os
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from database import get_conn
from admin_auth import verify_admin_token

router = APIRouter(prefix="/orders", tags=["Orders & Lalamove Tracking"])
ORDERS_DB_FILE = "orders_db.json"

def load_orders():
    conn = get_conn()
    if conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT data FROM orders ORDER BY created_at DESC;")
                return [row["data"] for row in cur.fetchall()]
        finally:
            conn.close()
    if not os.path.exists(ORDERS_DB_FILE):
        return []
    with open(ORDERS_DB_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def save_orders(orders):
    with open(ORDERS_DB_FILE, "w") as f:
        json.dump(orders, f, indent=2)

class CreateOrderRequest(BaseModel):
    user_id: str
    customer_name: str
    phone: str
    address: str
    product_name: str
    quantity: int = 1
    total_price: float
    payment_slip_base64: Optional[str] = None

class UpdateOrderTrackingRequest(BaseModel):
    status: str
    lalamove_link: Optional[str] = None
    rider_note: Optional[str] = None
    payment_status: Optional[str] = None

@router.post("/create")
def create_order(order: CreateOrderRequest):
    has_slip = bool(order.payment_slip_base64 and len(order.payment_slip_base64.strip()) > 20)
    new_order = {
        "order_id": f"ORD-{uuid.uuid4().hex[:6].upper()}",
        "invoice_no": f"INV-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:4].upper()}",
        "user_id": order.user_id,
        "customer_name": order.customer_name,
        "phone": order.phone,
        "address": order.address,
        "product_name": order.product_name,
        "quantity": order.quantity,
        "total_price": order.total_price,
        "payment_status": "SLIP UPLOADED (PENDING VERIFICATION)" if has_slip else "UNPAID",
        "payment_slip_base64": order.payment_slip_base64 if has_slip else None,
        "status": "Pending",
        "lalamove_link": "",
        "rider_note": "Payment slip received. Waiting for Admin verification & Lalamove rider.",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    conn = get_conn()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO orders (order_id, user_id, created_at, data) VALUES (%s, %s, %s, %s::jsonb);",
                        (new_order["order_id"], new_order["user_id"], new_order["created_at"], json.dumps(new_order))
                    )
            return {"status": "success", "order": new_order}
        finally:
            conn.close()

    orders = load_orders()
    orders.insert(0, new_order)
    save_orders(orders)
    return {"status": "success", "order": new_order}

@router.get("/user/{user_id}")
def get_user_orders(user_id: str):
    conn = get_conn()
    if conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT data FROM orders WHERE user_id = %s ORDER BY created_at DESC;", (user_id,))
                return {"orders": [row["data"] for row in cur.fetchall()]}
        finally:
            conn.close()
    orders = load_orders()
    user_orders = [o for o in orders if o["user_id"] == user_id]
    return {"orders": user_orders}

@router.get("/all")
def get_all_orders(admin=Depends(verify_admin_token)):
    return {"orders": load_orders()}

@router.put("/update/{order_id}")
def update_order_tracking(order_id: str, data: UpdateOrderTrackingRequest, admin=Depends(verify_admin_token)):
    conn = get_conn()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT data FROM orders WHERE order_id = %s;", (order_id,))
                    row = cur.fetchone()
                    if not row:
                        raise HTTPException(status_code=404, detail="Order not found")
                    o = row["data"]
                    o["status"] = data.status
                    if data.lalamove_link is not None:
                        o["lalamove_link"] = data.lalamove_link.strip()
                    if data.rider_note is not None:
                        o["rider_note"] = data.rider_note.strip()
                    if data.payment_status is not None:
                        o["payment_status"] = data.payment_status.strip()
                    cur.execute("UPDATE orders SET data = %s::jsonb WHERE order_id = %s;", (json.dumps(o), order_id))
                    return {"status": "updated", "order": o}
        finally:
            conn.close()

    orders = load_orders()
    for o in orders:
        if o["order_id"] == order_id:
            o["status"] = data.status
            if data.lalamove_link is not None:
                o["lalamove_link"] = data.lalamove_link.strip()
            if data.rider_note is not None:
                o["rider_note"] = data.rider_note.strip()
            if data.payment_status is not None:
                o["payment_status"] = data.payment_status.strip()
            save_orders(orders)
            return {"status": "updated", "order": o}
    raise HTTPException(status_code=404, detail="Order not found")

@router.delete("/delete/{order_id}")
def delete_order(order_id: str, admin=Depends(verify_admin_token)):
    conn = get_conn()
    if conn:
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM orders WHERE order_id = %s;", (order_id,))
            return {"status": "deleted", "order_id": order_id}
        finally:
            conn.close()

    orders = load_orders()
    new_orders = [o for o in orders if o["order_id"] != order_id]
    save_orders(new_orders)
    return {"status": "deleted", "order_id": order_id}
