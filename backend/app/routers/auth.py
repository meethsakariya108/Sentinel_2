from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from app.services.pin_service import PinService
from app.services.totp_service import TotpService
from app.services.oob_service import OobService
from app.services.webauthn_service import WebAuthnService
from app.database.connection import db

router = APIRouter(prefix="/auth", tags=["Authentication"])

# --- PIN SCHEMAS & ROUTES ---
class PinVerifyRequest(BaseModel):
    user_id: int
    pin: str

@router.post("/pin/verify")
def verify_pin(req: PinVerifyRequest):
    """Verifies a user's 6-digit payment PIN."""
    success = PinService.verify_user_pin(req.user_id, req.pin)
    return {"success": success}


# --- TOTP SCHEMAS & ROUTES ---
class TotpVerifyRequest(BaseModel):
    user_id: int
    token: str

@router.get("/totp/setup/{user_id}")
def setup_totp(user_id: int):
    """Generates a new TOTP secret and provisioning URI for the user."""
    # Fetch email from user profile
    user = db.execute_query("SELECT email FROM users WHERE id = ?", (user_id,))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    email = user[0]["email"]
    return TotpService.generate_totp_setup(user_id, email)

@router.post("/totp/verify")
def verify_totp(req: TotpVerifyRequest):
    """Verifies a TOTP token against the user's secret."""
    success = TotpService.verify_totp_token(req.user_id, req.token)
    return {"success": success}

@router.post("/totp/enable")
def enable_totp(req: TotpVerifyRequest):
    """Verifies and enables TOTP for the user during setup."""
    success = TotpService.enable_totp(req.user_id, req.token)
    return {"success": success}


# --- OUT OF BAND SCHEMAS & ROUTES ---
class OobActionRequest(BaseModel):
    challenge_id: int

@router.get("/oob/status/{transaction_id}")
def get_oob_status(transaction_id: int):
    """Polls the status of an OOB challenge for a transaction."""
    status = OobService.get_challenge_status(transaction_id)
    if not status:
        raise HTTPException(status_code=404, detail="No OOB challenge found for this transaction")
    return status

@router.get("/oob/pending/{user_id}")
def get_pending_oob(user_id: int):
    """Fetches all pending challenges for the secondary trusted device panel."""
    return OobService.get_pending_challenges_for_user(user_id)

@router.post("/oob/approve")
def approve_oob(req: OobActionRequest):
    """Approves a pending OOB challenge (from the trusted device)."""
    success = OobService.approve_challenge(req.challenge_id)
    return {"success": success}

@router.post("/oob/reject")
def reject_oob(req: OobActionRequest):
    """Rejects a pending OOB challenge (from the trusted device)."""
    success = OobService.reject_challenge(req.challenge_id)
    return {"success": success}


# --- WEBAUTHN / PASSKEY ROUTES ---
@router.get("/passkey/register/options/{user_id}")
def get_passkey_register_options(user_id: int):
    """Fetches options to enroll a new WebAuthn credential."""
    user = db.execute_query("SELECT email, name FROM users WHERE id = ?", (user_id,))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    email = user[0]["email"]
    name = user[0]["name"]
    return WebAuthnService.get_registration_options(user_id, email, name)

@router.post("/passkey/register/verify/{user_id}")
def verify_passkey_registration(user_id: int, req_data: Dict[str, Any]):
    """Verifies WebAuthn credentials registration response and stores key."""
    success = WebAuthnService.verify_registration(user_id, req_data)
    return {"success": success}

@router.get("/passkey/authenticate/options/{user_id}")
def get_passkey_auth_options(user_id: int):
    """Fetches assertion options to authenticate with a passkey."""
    return WebAuthnService.get_authentication_options(user_id)

@router.post("/passkey/authenticate/verify/{user_id}")
def verify_passkey_auth(user_id: int, req_data: Dict[str, Any]):
    """Verifies the passkey signature to authorize a payment."""
    success = WebAuthnService.verify_authentication(user_id, req_data)
    return {"success": success}
