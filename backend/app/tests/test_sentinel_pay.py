import sys
from pathlib import Path
import pytest

# Ensure backend folder is in path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from app.services.threat_profile_service import ThreatProfileService
from app.services.factor_selector import FactorSelector
from app.services.payment_service import PaymentService
from app.database.connection import db

# Initialize database once before running tests
@pytest.fixture(scope="module", autouse=True)
def setup_db():
    from app.config import config
    import os
    if config.SQLITE_DB_PATH.exists():
        try:
            os.remove(config.SQLITE_DB_PATH)
        except Exception:
            pass
    db.initialize_database()
    # Reset to known demo state
    db.execute_non_query("UPDATE accounts SET balance = 124580.00 WHERE user_id = (SELECT id FROM users WHERE persona='PRIYA')")
    db.execute_non_query("UPDATE accounts SET balance = 76400.00 WHERE user_id = (SELECT id FROM users WHERE persona='RAVI')")
    db.execute_non_query("UPDATE accounts SET balance = 18250.00 WHERE user_id = (SELECT id FROM users WHERE persona='LAKSHMI')")
    yield

# --- THREAT INFERENCE TESTS ---
def test_threat_inference_priya_sim_swap():
    indicators = {
        "sim_changed_hours": 2,
        "new_device": True,
        "geo_distance_km": 120.0,
        "payee_novelty": True,
        "velocity_score": 0.80,
        "remote_access_detected": False,
        "screen_share_detected": False,
        "device_trusted": False
    }
    result = ThreatProfileService.analyze_indicators(indicators)
    assert result["dominant_threat"] == "sim_swap"
    assert result["risk_score"] == 0.87
    assert result["threat_profile"]["sim_swap"] == 0.62

def test_threat_inference_ravi_remote_access():
    indicators = {
        "sim_changed_hours": 120,
        "new_device": False,
        "geo_distance_km": 0.0,
        "payee_novelty": True,
        "velocity_score": 0.30,
        "remote_access_detected": True,
        "screen_share_detected": True,
        "device_trusted": True
    }
    result = ThreatProfileService.analyze_indicators(indicators)
    assert result["dominant_threat"] == "device_compromise"
    assert result["risk_score"] == 0.78
    assert result["threat_profile"]["device_compromise"] == 0.58

def test_threat_inference_lakshmi_benign():
    indicators = {
        "sim_changed_hours": None,
        "new_device": False,
        "geo_distance_km": 0.0,
        "payee_novelty": False,
        "velocity_score": 0.10,
        "remote_access_detected": False,
        "screen_share_detected": False,
        "device_trusted": True
    }
    result = ThreatProfileService.analyze_indicators(indicators)
    assert result["dominant_threat"] == "benign"
    assert result["threat_profile"]["benign"] == 0.81


# --- FACTOR SELECTOR TESTS ---
def test_selector_priya_scenario():
    # SIM swap -> SMS OTP excluded, Passkey selected if enrolled
    transaction = {"amount": 80000.0, "payee_upi_id": "rahul@sentinel"}
    user_capabilities = {"sms_otp": True, "totp": True, "passkey": True, "oob": True, "pin": True}
    indicators = {"device_type": "SMARTPHONE", "new_device": True}
    threat_profile = {"sim_swap": 0.62, "device_compromise": 0.18, "phishing": 0.10, "stolen_device": 0.05, "benign": 0.05}
    
    result = FactorSelector.select_authentication_factor(
        transaction, user_capabilities, indicators, threat_profile
    )
    
    assert result["decision"] == "AUTHENTICATE"
    assert result["selected_factor"] == "passkey"
    
    # Assert SMS OTP is excluded
    excluded_names = [e["factor"] for e in result["excluded_factors"]]
    assert "sms_otp" in excluded_names
    
    # Check counterfactuals list contains SIM swap reason
    assert any("SIM had not changed recently" in cf for cf in result["counterfactuals"])

def test_selector_ravi_scenario():
    # Device compromise -> passkey and totp excluded, OOB selected
    transaction = {"amount": 45000.0, "payee_upi_id": "aarav@sentinel"}
    user_capabilities = {"sms_otp": True, "totp": True, "passkey": True, "oob": True, "pin": True}
    indicators = {"device_type": "SMARTPHONE", "new_device": False}
    threat_profile = {"sim_swap": 0.05, "device_compromise": 0.58, "phishing": 0.22, "stolen_device": 0.10, "benign": 0.05}
    
    result = FactorSelector.select_authentication_factor(
        transaction, user_capabilities, indicators, threat_profile
    )
    
    assert result["decision"] == "AUTHENTICATE"
    assert result["selected_factor"] == "oob"
    
    excluded_names = [e["factor"] for e in result["excluded_factors"]]
    assert "passkey" in excluded_names
    assert "totp" in excluded_names

def test_selector_lakshmi_scenario():
    # Feature Phone -> no passkey, benign context, PIN selected (small amount)
    transaction = {"amount": 2000.0, "payee_upi_id": "mom@sentinel"}
    user_capabilities = {"sms_otp": True, "totp": False, "passkey": False, "oob": False, "pin": True}
    indicators = {"device_type": "FEATURE_PHONE", "new_device": False}
    threat_profile = {"sim_swap": 0.03, "device_compromise": 0.03, "phishing": 0.05, "stolen_device": 0.08, "benign": 0.81}
    
    result = FactorSelector.select_authentication_factor(
        transaction, user_capabilities, indicators, threat_profile
    )
    
    assert result["decision"] == "AUTHENTICATE"
    assert result["selected_factor"] == "pin"
    
    excluded_names = [e["factor"] for e in result["excluded_factors"]]
    assert "passkey" in excluded_names # excluded due to feature phone capability

def test_selector_no_factors_block():
    # Large amount, no high-assurance factors enrolled -> BLOCK
    transaction = {"amount": 80000.0, "payee_upi_id": "rahul@sentinel"}
    # User lacks passkey and OOB
    user_capabilities = {"sms_otp": True, "totp": True, "passkey": False, "oob": False, "pin": True}
    indicators = {"device_type": "SMARTPHONE", "new_device": False}
    threat_profile = {"sim_swap": 0.05, "device_compromise": 0.05, "phishing": 0.05, "stolen_device": 0.05, "benign": 0.80}
    
    result = FactorSelector.select_authentication_factor(
        transaction, user_capabilities, indicators, threat_profile
    )
    
    assert result["decision"] == "BLOCK"
    assert result["selected_factor"] is None
    assert "We could not establish a safe authentication path" in result["explanation"]


# --- LEDGER BALANCE TESTS ---
def test_payment_ledger_success():
    # Lakshmi transfers 2,000 to Mom.
    # Lakshmi balance: 18,250. Mom balance: 25,000.
    lakshmi_id = db.execute_query("SELECT id FROM users WHERE persona='LAKSHMI'")[0]["id"]
    mom_id = db.execute_query("SELECT id FROM users WHERE name='Mom'")[0]["id"]
    
    # Prepare payment
    indicators = {
        "sim_changed_hours": 120,
        "new_device": False,
        "geo_distance_km": 0.0,
        "remote_access_detected": False,
        "screen_share_detected": False,
        "network_quality": "GOOD"
    }
    
    res = PaymentService.prepare_payment(
        sender_id=lakshmi_id,
        payee_upi_id="mom@sentinel",
        amount=2000.0,
        indicators=indicators
    )
    
    tx_id = res["transaction_id"]
    assert res["status"] == "AUTHENTICATION_REQUIRED"
    assert res["decision_record"]["selected_factor"] == "pin"
    
    # Execute payment with success auth
    exec_res = PaymentService.execute_payment(
        transaction_id=tx_id,
        auth_factor="PIN",
        auth_success=True
    )
    
    assert exec_res["success"] is True
    assert exec_res["status"] == "SUCCESS"
    
    # Check balances updated
    lakshmi_bal = db.execute_query("SELECT balance FROM accounts WHERE user_id = ?", (lakshmi_id,))[0]["balance"]
    mom_bal = db.execute_query("SELECT balance FROM accounts WHERE user_id = ?", (mom_id,))[0]["balance"]
    
    assert lakshmi_bal == 16250.0 # 18,250 - 2,000
    assert mom_bal == 27000.0 # 25,000 + 2,000

def test_payment_ledger_block_no_deduction():
    # Priya transfers 80,000 to Rahul. SIM swap occurs.
    # Priya has no passkeys.
    # Priya balance: 124,580.
    priya_id = db.execute_query("SELECT id FROM users WHERE persona='PRIYA'")[0]["id"]
    
    # Delete Priya's passkey to trigger block
    db.execute_non_query("DELETE FROM passkeys WHERE user_id = ?", (priya_id,))
    
    indicators = {
        "sim_changed_hours": 2,
        "new_device": True,
        "geo_distance_km": 120.0,
        "remote_access_detected": False,
        "screen_share_detected": False,
        "network_quality": "GOOD"
    }
    
    res = PaymentService.prepare_payment(
        sender_id=priya_id,
        payee_upi_id="rahul@sentinel",
        amount=80000.0,
        indicators=indicators
    )
    
    assert res["status"] == "BLOCKED"
    assert res["decision_record"]["decision"] == "BLOCK"
    
    # Assert balance remains unchanged
    priya_bal = db.execute_query("SELECT balance FROM accounts WHERE user_id = ?", (priya_id,))[0]["balance"]
    assert priya_bal == 124580.00
