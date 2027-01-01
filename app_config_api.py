import json
import os
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from secure_store_server import verify_hmac_signature

router = APIRouter()
CONFIG_FILE = "app_config.json"

DEFAULT_CONFIG = {
    "latest_version": "1.0.0",
    "force_update": False,
    "update_url": "https://onrender.com",
    "show_popup": False,
    "popup_title": "Welcome to STUFF",
    "popup_message": "Check out our latest updates and offers!"
}

class AppConfigModel(BaseModel):
    latest_version: str
    force_update: bool
    update_url: str
    show_popup: bool
    popup_title: str
    popup_message: str

def load_config() -> dict:
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        return DEFAULT_CONFIG
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

@router.get("/app-config")
async def get_app_config():
    return load_config()

@router.post("/admin/app-config", dependencies=[Depends(verify_hmac_signature)])
async def update_app_config(config: AppConfigModel):
    data = config.model_dump()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return {"status": "config_updated", "config": data}
