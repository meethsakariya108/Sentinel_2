from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List
from app.database.connection import db, seed_hash_pin

router = APIRouter(prefix="/demo", tags=["Demo"])

PERSONAS_DETAILS = {
    "PRIYA": {
        "name": "Priya Sharma",
        "upi_id": "priya@sentinel",
        "description": "SIM swap fraud scenario. Bypasses compromised SMS OTP in favor of enrolled Passkey. Blocks transaction if passkey fails.",
        "target_amount": 80000.00,
        "payee_upi": "rahul@sentinel",
        "payee_name": "Rahul Mehta",
        "default_balance": 124580.00,
        "indicators": {
            "sim_changed_hours": 2,
            "new_device": True,
            "geo_distance_km": 120.0,
            "velocity_score": 0.80,
            "remote_access_detected": False,
            "screen_share_detected": False,
            "network_quality": "GOOD"
        }
    },
    "RAVI": {
        "name": "Ravi Mehta",
        "upi_id": "ravi@sentinel",
        "description": "Remote-access malware compromise. Excludes compromised Device channel factors (Passkey, TOTP) and selects Out-of-band network verification.",
        "target_amount": 45000.00,
        "payee_upi": "aarav@sentinel",
        "payee_name": "Aarav Enterprises",
        "default_balance": 76400.00,
        "indicators": {
            "sim_changed_hours": 120, # Normal
            "new_device": False,
            "geo_distance_km": 0.0,
            "velocity_score": 0.30,
            "remote_access_detected": True,
            "screen_share_detected": True,
            "network_quality": "GOOD"
        }
    },
    "LAKSHMI": {
        "name": "Lakshmi Patel",
        "upi_id": "lakshmi@sentinel",
        "description": "Financial inclusion scenario. Features feature phone (no Passkey/biometrics capability) but clean benign context. Safely defaults to PIN.",
        "target_amount": 2000.00,
        "payee_upi": "mom@sentinel",
        "payee_name": "Mom",
        "default_balance": 18250.00,
        "indicators": {
            "sim_changed_hours": None,
            "new_device": False,
            "geo_distance_km": 0.0,
            "velocity_score": 0.10,
            "remote_access_detected": False,
            "screen_share_detected": False,
            "network_quality": "GOOD"
        }
    }
}

@router.get("/personas")
def get_personas():
    """Returns details of all seeded demo personas."""
    return PERSONAS_DETAILS

@router.post("/personas/{persona}/activate")
def activate_persona(persona: str):
    """
    Resets the database state (balances, payee linkages, device registrations)
    for the selected demo persona to guarantee a clean and repeatable demo.
    """
    persona_upper = persona.upper()
    if persona_upper not in PERSONAS_DETAILS:
        raise HTTPException(status_code=404, detail="Persona not found")
        
    details = PERSONAS_DETAILS[persona_upper]
    
    try:
        # Reset balances for all three accounts
        db.execute_non_query("UPDATE accounts SET balance = 124580.00 WHERE user_id = (SELECT id FROM users WHERE persona='PRIYA')")
        db.execute_non_query("UPDATE accounts SET balance = 76400.00 WHERE user_id = (SELECT id FROM users WHERE persona='RAVI')")
        db.execute_non_query("UPDATE accounts SET balance = 18250.00 WHERE user_id = (SELECT id FROM users WHERE persona='LAKSHMI')")
        
        # Recover default state of payees
        db.execute_non_query("UPDATE payees SET is_known = 0 WHERE upi_id = 'rahul@sentinel'")
        db.execute_non_query("UPDATE payees SET is_known = 1 WHERE upi_id = 'aarav@sentinel'")
        db.execute_non_query("UPDATE payees SET is_known = 1 WHERE upi_id = 'mom@sentinel'")
        
        # Recover default devices state
        db.execute_non_query("DELETE FROM oob_challenges")
        db.execute_non_query("DELETE FROM auth_attempts")
        
        # Reset Priya's passkey and TOTP setup
        priya_id_res = db.execute_query("SELECT id FROM users WHERE persona='PRIYA'")
        if priya_id_res:
            pid = priya_id_res[0]["id"]
            db.execute_non_query("DELETE FROM passkeys WHERE user_id = ?", (pid,))
            db.execute_non_query("DELETE FROM totp_credentials WHERE user_id = ?", (pid,))
            
            # Recreate seeded state for Priya
            db.execute_non_query(
                "INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, ?, ?)",
                (pid, 'mock_cred_priya_123', 'mock_pubkey_priya_data', 0, 'internal')
            )
            db.execute_non_query(
                "INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES (?, ?, 1)",
                (pid, 'ORSXG5BRGIZTINJWG44DS')
            )
            
        # Reset Ravi's passkey and TOTP setup
        ravi_id_res = db.execute_query("SELECT id FROM users WHERE persona='RAVI'")
        if ravi_id_res:
            rid = ravi_id_res[0]["id"]
            db.execute_non_query("DELETE FROM passkeys WHERE user_id = ?", (rid,))
            db.execute_non_query("DELETE FROM totp_credentials WHERE user_id = ?", (rid,))
            
            # Recreate seeded state for Ravi
            db.execute_non_query(
                "INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, ?, ?)",
                (rid, 'mock_cred_ravi_456', 'mock_pubkey_ravi_data', 0, 'internal')
            )
            db.execute_non_query(
                "INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES (?, ?, 1)",
                (rid, 'MJXW6ZDFPEQHO33SN5TGC')
            )
            
        # Clear recent transactions created during demo to keep history clean,
        # but keep the original 3 history transactions seeded
        db.execute_non_query(
            "DELETE FROM transactions WHERE description LIKE 'Payment of %'"
        )
        
        # Reset balances of receivers to default values
        db.execute_non_query("UPDATE accounts SET balance = 50000.00 WHERE user_id = (SELECT id FROM users WHERE name='Rahul Mehta')")
        db.execute_non_query("UPDATE accounts SET balance = 100000.00 WHERE user_id = (SELECT id FROM users WHERE name='Aarav Enterprises')")
        db.execute_non_query("UPDATE accounts SET balance = 25000.00 WHERE user_id = (SELECT id FROM users WHERE name='Mom')")

        return {
            "success": True,
            "message": f"Demo persona {persona_upper} activated, environment reset successful.",
            "details": details
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database reset error: {e}")
