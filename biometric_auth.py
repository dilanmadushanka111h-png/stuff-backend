import os
import json
import base64
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature

router = APIRouter(prefix="/biometric", tags=["Biometric Auth"])

SECRET_JWT_KEY = os.getenv("JWT_SECRET", "CHANGE_THIS_SUPER_SECRET_KEY_2026")
KEYS_FILE = "biometric_keys.json"
active_challenges = {}

def load_keys():
    if os.path.exists(KEYS_FILE):
        try:
            with open(KEYS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_keys(keys):
    with open(KEYS_FILE, "w") as f:
        json.dump(keys, f)

class RegisterBiometricRequest(BaseModel):
    user_id: str
    public_key_pem: str

class VerifyBiometricRequest(BaseModel):
    user_id: str
    signature_b64: str

@router.post("/register")
def register_biometric(data: RegisterBiometricRequest):
    keys = load_keys()
    keys[data.user_id] = data.public_key_pem
    save_keys(keys)
    return {"status": "Biometric Public Key Registered Successfully"}

@router.get("/challenge/{user_id}")
def get_challenge(user_id: str):
    keys = load_keys()
    if user_id not in keys:
        raise HTTPException(status_code=404, detail="Biometric not enabled for this user")
    challenge = base64.b64encode(os.urandom(32)).decode('utf-8')
    active_challenges[user_id] = challenge
    return {"challenge": challenge}

@router.post("/verify")
def verify_biometric(data: VerifyBiometricRequest):
    user_id = data.user_id
    keys = load_keys()
    if user_id not in keys or user_id not in active_challenges:
        raise HTTPException(status_code=400, detail="Invalid request or challenge expired")

    challenge = active_challenges.pop(user_id).encode('utf-8')
    public_key_pem = keys[user_id].encode('utf-8')
    signature = base64.b64decode(data.signature_b64)

    try:
        public_key = serialization.load_pem_public_key(public_key_pem)
        public_key.verify(signature, challenge, ec.ECDSA(hashes.SHA256()))
        token = jwt.encode(
            {"sub": user_id, "role": "user", "exp": datetime.now(timezone.utc) + timedelta(hours=24)},
            SECRET_JWT_KEY,
            algorithm="HS256"
        )
        return {"status": "success", "access_token": token}
    except InvalidSignature:
        raise HTTPException(status_code=401, detail="Biometric verification failed (Invalid Signature)")
