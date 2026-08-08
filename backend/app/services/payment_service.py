import json
import logging
from typing import Dict, Any, Optional
import datetime

from app.database.connection import db
from app.services.threat_profile_service import ThreatProfileService
from app.services.factor_selector import FactorSelector
from app.services.oob_service import OobService

logger = logging.getLogger("sentinel_pay.payment_service")

class PaymentService:
    @staticmethod
    def prepare_payment(
        sender_id: int,
        payee_upi_id: str,
        amount: float,
        indicators: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validates the transaction request, runs the threat engine, 
        selects the authentication factor, and persists the security decision.
        """
        # 1. Validate sender account and balance
        sender_acc = db.execute_query(
            "SELECT balance, status FROM accounts WHERE user_id = ?", (sender_id,)
        )
        if not sender_acc:
            raise ValueError("Sender account not found")
        if sender_acc[0]["status"] != "ACTIVE":
            raise ValueError("Sender account is inactive")
        if sender_acc[0]["balance"] < amount:
            raise ValueError("Insufficient balance")

        # 2. Get/Validate receiver (UPI search)
        receiver = db.execute_query(
            "SELECT id, name FROM users WHERE upi_id = ?", (payee_upi_id,)
        )
        receiver_id = receiver[0]["id"] if receiver else None
        
        # Determine if payee is known/novelty
        payee_record = db.execute_query(
            "SELECT is_known FROM payees WHERE owner_user_id = ? AND upi_id = ?",
            (sender_id, payee_upi_id)
        )
        payee_novelty = not payee_record or payee_record[0]["is_known"] == 0
        indicators["payee_novelty"] = payee_novelty

        # 3. Handle device registration / lookup
        device_hash = indicators.get("fingerprint_hash")
        device_id = None
        device_trusted = True
        
        if device_hash:
            device = db.execute_query(
                "SELECT id, trusted FROM devices WHERE user_id = ? AND fingerprint_hash = ?",
                (sender_id, device_hash)
            )
            if device:
                device_id = device[0]["id"]
                device_trusted = bool(device[0]["trusted"])
            else:
                # Register new device
                screen_width = indicators.get("screen_width")
                screen_height = indicators.get("screen_height")
                user_agent = indicators.get("user_agent")
                timezone = indicators.get("timezone")
                concurrency = indicators.get("hardware_concurrency")
                
                # New device defaults to trusted=0 if there are active threats, or 1 in general
                # For demo purposes, we will default it to trusted=1 unless specified
                is_new_device_trusted = 1 if indicators.get("device_type") == "SMARTPHONE" else 0
                
                device_id = db.execute_non_query(
                    """
                    INSERT INTO devices (user_id, fingerprint_hash, user_agent, screen_width, screen_height, timezone, hardware_concurrency, trusted)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (sender_id, device_hash, user_agent, screen_width, screen_height, timezone, concurrency, is_new_device_trusted)
                )
                device_trusted = bool(is_new_device_trusted)
                
        indicators["device_trusted"] = device_trusted
        indicators["new_device"] = device_id is None or not device_trusted

        # Fetch sender metadata to determine device capabilities
        sender_user = db.execute_query("SELECT device_type, oob_enabled FROM users WHERE id = ?", (sender_id,))
        device_type = sender_user[0]["device_type"] if sender_user else "SMARTPHONE"
        oob_enabled = bool(sender_user[0]["oob_enabled"]) if sender_user else False
        indicators["device_type"] = device_type

        # 4. Create PENDING transaction
        tx_id = db.execute_non_query(
            """
            INSERT INTO transactions (sender_user_id, receiver_user_id, amount, currency, status, description)
            VALUES (?, ?, ?, 'INR', 'PENDING', ?)
            """,
            (sender_id, receiver_id, amount, f"Payment of ₹{amount:,.2f} to {payee_upi_id}")
        )

        # 5. Extract user capabilities
        has_passkey = len(db.execute_query("SELECT id FROM passkeys WHERE user_id = ?", (sender_id,))) > 0
        totp_cred = db.execute_query("SELECT enabled FROM totp_credentials WHERE user_id = ?", (sender_id,))
        has_totp = len(totp_cred) > 0 and bool(totp_cred[0]["enabled"])
        
        user_capabilities = {
            "sms_otp": True, # Always available
            "totp": has_totp,
            "passkey": has_passkey,
            "oob": oob_enabled,
            "pin": True # Always available as seeded
        }

        # 6. Run threat profile engine
        analysis = ThreatProfileService.analyze_indicators(indicators)
        threat_profile = analysis["threat_profile"]
        risk_score = analysis["risk_score"]
        dominant_threat = analysis["dominant_threat"]

        # 7. Run factor selector
        decision_record = FactorSelector.select_authentication_factor(
            transaction={"amount": amount, "payee_upi_id": payee_upi_id},
            user_capabilities=user_capabilities,
            indicators=indicators,
            threat_profile=threat_profile
        )
        
        decision = decision_record["decision"]
        selected_factor = decision_record["selected_factor"]

        # Update transaction status based on decision
        final_tx_status = "AUTHENTICATION_REQUIRED"
        if decision == "BLOCK":
            final_tx_status = "BLOCKED"
        elif decision == "APPROVE": # Fallback (not used since we always authenticate)
            final_tx_status = "PROCESSING"

        # Update transaction in DB
        db.execute_non_query(
            "UPDATE transactions SET status = ? WHERE id = ?", (final_tx_status, tx_id)
        )

        # 8. Persist security indicators
        db.execute_non_query(
            """
            INSERT INTO security_indicators (transaction_id, device_id, sim_changed_hours, new_device, geo_distance_km, payee_novelty, velocity_score, remote_access_detected, network_quality, screen_share_detected)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tx_id,
                device_id,
                indicators.get("sim_changed_hours"),
                1 if indicators.get("new_device") else 0,
                indicators.get("geo_distance_km", 0.0),
                1 if indicators.get("payee_novelty") else 0,
                indicators.get("velocity_score", 0.0),
                1 if indicators.get("remote_access_detected") else 0,
                indicators.get("network_quality", "GOOD"),
                1 if indicators.get("screen_share_detected") else 0
            )
        )

        # 9. Persist security decision
        db.execute_non_query(
            """
            INSERT INTO security_decisions (transaction_id, risk_score, threat_profile_json, dominant_threat, selected_factor, decision, excluded_factors_json, counterfactuals_json, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tx_id,
                risk_score,
                json.dumps(threat_profile),
                dominant_threat,
                selected_factor,
                decision,
                json.dumps(decision_record["excluded_factors"]),
                json.dumps(decision_record["counterfactuals"]),
                decision_record["explanation"]
            )
        )

        # 10. Generate challenge if OOB is selected
        oob_challenge = None
        if selected_factor == "oob" and decision == "AUTHENTICATE":
            oob_challenge = OobService.create_challenge(tx_id, sender_id)

        return {
            "transaction_id": tx_id,
            "status": final_tx_status,
            "decision_record": {
                "decision": decision,
                "selected_factor": selected_factor,
                "risk_score": risk_score,
                "dominant_threat": dominant_threat,
                "threat_profile": threat_profile,
                "excluded_factors": decision_record["excluded_factors"],
                "counterfactuals": decision_record["counterfactuals"],
                "explanation": decision_record["explanation"]
            },
            "oob_challenge": oob_challenge
        }

    @staticmethod
    def execute_payment(
        transaction_id: int,
        auth_factor: str,
        auth_success: bool,
        failure_reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Processes authentication result and performs atomic ledger updates
        if authentication succeeds.
        """
        # Fetch transaction details
        tx = db.execute_query(
            "SELECT sender_user_id, receiver_user_id, amount, status FROM transactions WHERE id = ?",
            (transaction_id,)
        )
        if not tx:
            return {"success": False, "message": "Transaction not found"}
            
        transaction = tx[0]
        if transaction["status"] != "AUTHENTICATION_REQUIRED":
            return {
                "success": False,
                "message": f"Transaction is in invalid state: {transaction['status']}"
            }

        sender_id = transaction["sender_user_id"]
        receiver_id = transaction["receiver_user_id"]
        amount = transaction["amount"]

        # Record attempt log
        db.execute_non_query(
            "INSERT INTO auth_attempts (transaction_id, factor, status, reason) VALUES (?, ?, ?, ?)",
            (transaction_id, auth_factor.upper(), "SUCCESS" if auth_success else "FAILED", failure_reason)
        )

        if not auth_success:
            # Payment failed auth
            db.execute_non_query(
                "UPDATE transactions SET status = 'FAILED' WHERE id = ?", (transaction_id,)
            )
            return {
                "success": False,
                "status": "FAILED",
                "message": f"Authentication failed: {failure_reason or 'Verification failed'}"
            }

        # Verify sender has enough balance at final execution time
        sender_acc = db.execute_query(
            "SELECT id, balance FROM accounts WHERE user_id = ?", (sender_id,)
        )
        if not sender_acc or sender_acc[0]["balance"] < amount:
            db.execute_non_query(
                "UPDATE transactions SET status = 'FAILED' WHERE id = ?", (transaction_id,)
            )
            return {"success": False, "status": "FAILED", "message": "Insufficient balance at completion"}

        # Execute simulated ledger updates in a single transaction
        queries = []
        # 1. Deduct sender
        queries.append(
            ("UPDATE accounts SET balance = balance - ? WHERE user_id = ?", (amount, sender_id))
        )
        # 2. Credit receiver (if internal user, e.g. Mom, Rahul, Aarav)
        if receiver_id:
            queries.append(
                ("UPDATE accounts SET balance = balance + ? WHERE user_id = ?", (amount, receiver_id))
            )
        # 3. Mark transaction as SUCCESS
        completed_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        queries.append(
            ("UPDATE transactions SET status = 'SUCCESS', completed_at = ? WHERE id = ?", (completed_str, transaction_id))
        )

        try:
            db.execute_transaction(queries)
            logger.info(f"Payment successful: Transaction {transaction_id} executed. ₹{amount} moved.")
            return {
                "success": True,
                "status": "SUCCESS",
                "transaction_id": transaction_id,
                "amount": amount,
                "completed_at": completed_str
            }
        except Exception as e:
            logger.error(f"Failed to execute payment ledger transaction: {e}")
            db.execute_non_query(
                "UPDATE transactions SET status = 'FAILED' WHERE id = ?", (transaction_id,)
            )
            return {"success": False, "status": "FAILED", "message": "Internal ledger execution error"}

    @staticmethod
    def block_payment(transaction_id: int, reason: str) -> bool:
        """Explicitly blocks a payment."""
        db.execute_non_query(
            "UPDATE transactions SET status = 'BLOCKED' WHERE id = ?", (transaction_id,)
        )
        db.execute_non_query(
            "INSERT INTO auth_attempts (transaction_id, factor, status, reason) VALUES (?, 'NONE', 'FAILED', ?)",
            (transaction_id, f"Blocked: {reason}")
        )
        return True
