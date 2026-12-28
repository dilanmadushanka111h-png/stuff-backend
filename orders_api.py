import json
import os
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/orders", tags=["Orders & Lalamove Tracking"])
ORDERS_DB_FILE = "orders_db.json"

def load_orders():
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

class UpdateOrderTrackingRequest(BaseModel):
    status: str  # Pending, Preparing, Out for Delivery, Delivered, Cancelled
    lalamove_link: Optional[str] = None
    rider_note: Optional[str] = None

# 1. User විසින් නව Order එකක් දැමීම
@router.post("/create")
def create_order(order: CreateOrderRequest):
    orders = load_orders()
    new_order = {
        "order_id": f"ORD-{uuid.uuid4().hex[:6].upper()}",
        "user_id": order.user_id,
        "customer_name": order.customer_name,
        "phone": order.phone,
        "address": order.address,
        "product_name": order.product_name,
        "quantity": order.quantity,
        "total_price": order.total_price,
        "status": "Pending",
        "lalamove_link": "",
        "rider_note": "Order received. Waiting for Lalamove rider assignment.",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    orders.insert(0, new_order)
    save_orders(orders)
    return {"status": "success", "order": new_order}

# 2. User ට තමන්ගේ Orders සහ Tracking Link බැලීම
@router.get("/user/{user_id}")
def get_user_orders(user_id: str):
    orders = load_orders()
    user_orders = [o for o in orders if o["user_id"] == user_id]
    return {"orders": user_orders}

# 3. Admin ට සියලුම Orders බැලීම
@router.get("/all")
def get_all_orders():
    return {"orders": load_orders()}

# 4. Admin විසින් Lalamove Tracking Link එක සහ Status එක Update කිරීම
@router.put("/update/{order_id}")
def update_order_tracking(order_id: str, data: UpdateOrderTrackingRequest):
    orders = load_orders()
    for o in orders:
        if o["order_id"] == order_id:
            o["status"] = data.status
            if data.lalamove_link is not None:
                o["lalamove_link"] = data.lalamove_link.strip()
            if data.rider_note is not None:
                o["rider_note"] = data.rider_note.strip()
            save_orders(orders)
            return {"status": "updated", "order": o}
    raise HTTPException(status_code=404, detail="Order not found")
