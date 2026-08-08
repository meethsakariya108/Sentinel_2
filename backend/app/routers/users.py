from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.database.connection import db

router = APIRouter(prefix="/users", tags=["Users"])

class AccountResponse(BaseModel):
    id: int
    user_id: int
    balance: float
    currency: str
    status: str

class UserResponse(BaseModel):
    id: int
    name: str
    phone: str
    email: str
    upi_id: str
    persona: str
    device_type: str
    balance: float

class PayeeResponse(BaseModel):
    id: int
    owner_user_id: int
    name: str
    upi_id: str
    phone: str
    is_known: bool

@router.get("/", response_model=List[UserResponse])
def get_users():
    """Fetches all seeded users along with their available balances."""
    query = """
        SELECT u.id, u.name, u.phone, u.email, u.upi_id, u.persona, u.device_type, a.balance
        FROM users u
        LEFT JOIN accounts a ON u.id = a.user_id
    """
    results = db.execute_query(query)
    return results

@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int):
    """Fetches details for a specific user."""
    query = """
        SELECT u.id, u.name, u.phone, u.email, u.upi_id, u.persona, u.device_type, a.balance
        FROM users u
        LEFT JOIN accounts a ON u.id = a.user_id
        WHERE u.id = ?
    """
    results = db.execute_query(query, (user_id,))
    if not results:
        raise HTTPException(status_code=404, detail="User not found")
    return results[0]

@router.get("/{user_id}/accounts", response_model=List[AccountResponse])
def get_user_accounts(user_id: int):
    """Fetches all accounts owned by a user."""
    query = "SELECT id, user_id, balance, currency, status FROM accounts WHERE user_id = ?"
    results = db.execute_query(query, (user_id,))
    return results

@router.get("/{user_id}/payees", response_model=List[PayeeResponse])
def get_user_payees(user_id: int):
    """Fetches all linked/suggested payees for a user."""
    query = "SELECT id, owner_user_id, name, upi_id, phone, is_known FROM payees WHERE owner_user_id = ?"
    results = db.execute_query(query, (user_id,))
    # SQLite returns integers for booleans, we map it to boolean in Pydantic automatically
    return results
