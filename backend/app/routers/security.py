import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.database.connection import db

router = APIRouter(prefix="/security", tags=["Security"])

class DecisionHistoryResponse(BaseModel):
    id: int
    transaction_id: int
    amount: float
    payee_name: str
    risk_score: float
    dominant_threat: str
    selected_factor: Optional[str] = None
    decision: str
    created_at: str
    explanation: Optional[str] = None

@router.get("/history/{user_id}", response_model=List[DecisionHistoryResponse])
def get_security_history(user_id: int):
    """
    Fetches historical security decisions for a user's transactions
    to populate the Security Center audit trail.
    """
    query = """
        SELECT sd.id, sd.transaction_id, t.amount, COALESCE(ur.name, 'External Payee') as payee_name,
               sd.risk_score, sd.dominant_threat, sd.selected_factor, sd.decision, sd.created_at, sd.explanation
        FROM security_decisions sd
        JOIN transactions t ON sd.transaction_id = t.id
        LEFT JOIN users ur ON t.receiver_user_id = ur.id
        WHERE t.sender_user_id = ?
        ORDER BY sd.id DESC
    """
    results = db.execute_query(query, (user_id,))
    return results

@router.get("/decision/{transaction_id}")
def get_security_decision(transaction_id: int):
    """Fetches a specific security decision including parsed JSONs."""
    query = """
        SELECT id, transaction_id, risk_score, threat_profile_json, dominant_threat, 
               selected_factor, decision, excluded_factors_json, counterfactuals_json, explanation, created_at
        FROM security_decisions
        WHERE transaction_id = ?
    """
    results = db.execute_query(query, (transaction_id,))
    if not results:
        raise HTTPException(status_code=404, detail="Decision not found")
        
    dec = results[0]
    return {
        "id": dec["id"],
        "transaction_id": dec["transaction_id"],
        "risk_score": dec["risk_score"],
        "threat_profile": json.loads(dec["threat_profile_json"]),
        "dominant_threat": dec["dominant_threat"],
        "selected_factor": dec["selected_factor"],
        "decision": dec["decision"],
        "excluded_factors": json.loads(dec["excluded_factors_json"]),
        "counterfactuals": json.loads(dec["counterfactuals_json"]),
        "explanation": dec["explanation"],
        "created_at": dec["created_at"]
    }
