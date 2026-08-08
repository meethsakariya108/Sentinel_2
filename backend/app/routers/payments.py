from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.database.connection import db
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["Payments"])

class PreparePaymentRequest(BaseModel):
    sender_id: int
    payee_upi_id: str
    amount: float
    
    # Device / Demo Indicators
    sim_changed_hours: Optional[float] = None
    new_device: Optional[bool] = False
    geo_distance_km: Optional[float] = 0.0
    velocity_score: Optional[float] = 0.0
    remote_access_detected: Optional[bool] = False
    screen_share_detected: Optional[bool] = False
    network_quality: Optional[str] = "GOOD"
    
    # Fingerprint data
    fingerprint_hash: Optional[str] = None
    user_agent: Optional[str] = None
    screen_width: Optional[int] = None
    screen_height: Optional[int] = None
    timezone: Optional[str] = None
    hardware_concurrency: Optional[int] = None

class ExecutePaymentRequest(BaseModel):
    transaction_id: int
    auth_factor: str
    auth_success: bool
    failure_reason: Optional[str] = None

class TransactionHistoryResponse(BaseModel):
    id: int
    sender_user_id: int
    sender_name: str
    receiver_user_id: Optional[int] = None
    receiver_name: Optional[str] = None
    amount: float
    currency: str
    status: str
    description: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None
    # Joined security details
    risk_score: Optional[float] = None
    dominant_threat: Optional[str] = None
    selected_factor: Optional[str] = None

@router.post("/prepare")
def prepare_payment(req: PreparePaymentRequest):
    """
    Analyzes risk and selects the appropriate authentication factor.
    Returns a PENDING or BLOCKED transaction record.
    """
    indicators = {
        "sim_changed_hours": req.sim_changed_hours,
        "new_device": req.new_device,
        "geo_distance_km": req.geo_distance_km,
        "velocity_score": req.velocity_score,
        "remote_access_detected": req.remote_access_detected,
        "screen_share_detected": req.screen_share_detected,
        "network_quality": req.network_quality,
        "fingerprint_hash": req.fingerprint_hash,
        "user_agent": req.user_agent,
        "screen_width": req.screen_width,
        "screen_height": req.screen_height,
        "timezone": req.timezone,
        "hardware_concurrency": req.hardware_concurrency
    }
    
    try:
        result = PaymentService.prepare_payment(
            sender_id=req.sender_id,
            payee_upi_id=req.payee_upi_id,
            amount=req.amount,
            indicators=indicators
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to prepare payment: {e}")

@router.post("/execute")
def execute_payment(req: ExecutePaymentRequest):
    """
    Executes transaction and commits ledger update if auth matches.
    """
    result = PaymentService.execute_payment(
        transaction_id=req.transaction_id,
        auth_factor=req.auth_factor,
        auth_success=req.auth_success,
        failure_reason=req.failure_reason
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result

@router.get("/history/{user_id}", response_model=List[TransactionHistoryResponse])
def get_transaction_history(user_id: int):
    """Fetches payment history for a user (both sent and received)."""
    query = """
        SELECT t.id, t.sender_user_id, us.name as sender_name, t.receiver_user_id, ur.name as receiver_name, 
               t.amount, t.currency, t.status, t.description, t.created_at, t.completed_at,
               sd.risk_score, sd.dominant_threat, sd.selected_factor
        FROM transactions t
        JOIN users us ON t.sender_user_id = us.id
        LEFT JOIN users ur ON t.receiver_user_id = ur.id
        LEFT JOIN security_decisions sd ON t.id = sd.transaction_id
        WHERE t.sender_user_id = ? OR t.receiver_user_id = ?
        ORDER BY t.created_at DESC
    """
    results = db.execute_query(query, (user_id, user_id))
    return results

@router.get("/{transaction_id}")
def get_transaction_details(transaction_id: int):
    """Fetches full transaction, indicator, and security decision logs."""
    tx_query = """
        SELECT t.id, t.sender_user_id, us.name as sender_name, us.upi_id as sender_upi, t.receiver_user_id, ur.name as receiver_name, ur.upi_id as receiver_upi, 
               t.amount, t.currency, t.status, t.description, t.created_at, t.completed_at
        FROM transactions t
        JOIN users us ON t.sender_user_id = us.id
        LEFT JOIN users ur ON t.receiver_user_id = ur.id
        WHERE t.id = ?
    """
    tx_res = db.execute_query(tx_query, (transaction_id,))
    if not tx_res:
        raise HTTPException(status_code=404, detail="Transaction not found")
        
    dec_query = """
        SELECT risk_score, threat_profile_json, dominant_threat, selected_factor, decision, excluded_factors_json, counterfactuals_json, explanation
        FROM security_decisions
        WHERE transaction_id = ?
    """
    dec_res = db.execute_query(dec_query, (transaction_id,))
    
    ind_query = """
        SELECT sim_changed_hours, new_device, geo_distance_km, payee_novelty, velocity_score, remote_access_detected, network_quality, screen_share_detected
        FROM security_indicators
        WHERE transaction_id = ?
    """
    ind_res = db.execute_query(ind_query, (transaction_id,))
    
    # Parse json strings
    decision_info = {}
    if dec_res:
        dec = dec_res[0]
        decision_info = {
            "risk_score": dec["risk_score"],
            "threat_profile": json.loads(dec["threat_profile_json"]),
            "dominant_threat": dec["dominant_threat"],
            "selected_factor": dec["selected_factor"],
            "decision": dec["decision"],
            "excluded_factors": json.loads(dec["excluded_factors_json"]),
            "counterfactuals": json.loads(dec["counterfactuals_json"]),
            "explanation": dec["explanation"]
        }
        
    return {
        "transaction": tx_res[0],
        "security_decision": decision_info,
        "indicators": ind_res[0] if ind_res else {}
    }
