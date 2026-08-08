import secrets
import datetime
import logging
from app.database.connection import db

logger = logging.getLogger("sentinel_pay.oob_service")

class OobService:
    @staticmethod
    def create_challenge(transaction_id: int, user_id: int) -> dict:
        """
        Creates a new PENDING out-of-band verification challenge for a transaction.
        Challenge expires in 2 minutes.
        """
        challenge_code = f"OOB-{secrets.randbelow(900000) + 100000}"
        expires_at = datetime.datetime.now() + datetime.timedelta(minutes=2)
        
        # SQLite vs SQL Server timestamp formatting
        expires_str = expires_at.strftime("%Y-%m-%d %H:%M:%S")
        
        query = """
            INSERT INTO oob_challenges (transaction_id, user_id, challenge, status, expires_at)
            VALUES (?, ?, ?, 'PENDING', ?)
        """
        db.execute_non_query(query, (transaction_id, user_id, challenge_code, expires_str))
        
        logger.info(f"OOB challenge {challenge_code} created for user {user_id}, transaction {transaction_id}")
        return {
            "challenge": challenge_code,
            "status": "PENDING",
            "expires_at": expires_str
        }

    @staticmethod
    def get_challenge_status(transaction_id: int) -> dict:
        """Fetches the latest challenge status for a transaction, handles expiration."""
        query = """
            SELECT id, challenge, status, expires_at
            FROM oob_challenges
            WHERE transaction_id = ?
            ORDER BY id DESC
        """
        results = db.execute_query(query, (transaction_id,))
        if not results:
            return None
            
        challenge = results[0]
        # Check expiration
        expires_at = datetime.datetime.strptime(challenge["expires_at"].split(".")[0], "%Y-%m-%d %H:%M:%S")
        if challenge["status"] == "PENDING" and datetime.datetime.now() > expires_at:
            # Mark as expired in db
            db.execute_non_query(
                "UPDATE oob_challenges SET status = 'EXPIRED' WHERE id = ?",
                (challenge["id"],)
            )
            challenge["status"] = "EXPIRED"
            
        return challenge

    @staticmethod
    def get_pending_challenges_for_user(user_id: int) -> list:
        """Returns any pending challenges that a trusted device can approve."""
        # Query join transactions to show amount and payee info on approval panel
        query = """
            SELECT c.id, c.transaction_id, c.challenge, c.status, c.expires_at, t.amount, p.name as payee_name
            FROM oob_challenges c
            JOIN transactions t ON c.transaction_id = t.id
            JOIN users u ON t.sender_user_id = u.id
            LEFT JOIN users p ON t.receiver_user_id = p.id
            WHERE c.user_id = ? AND c.status = 'PENDING'
            ORDER BY c.id DESC
        """
        results = db.execute_query(query, (user_id,))
        
        # Filter out expired challenges
        pending = []
        for c in results:
            expires_at = datetime.datetime.strptime(c["expires_at"].split(".")[0], "%Y-%m-%d %H:%M:%S")
            if datetime.datetime.now() > expires_at:
                db.execute_non_query(
                    "UPDATE oob_challenges SET status = 'EXPIRED' WHERE id = ?",
                    (c["id"],)
                )
            else:
                pending.append(c)
        return pending

    @staticmethod
    def approve_challenge(challenge_id: int) -> bool:
        """Approves a pending OOB challenge, enabling the transaction to complete."""
        query = "UPDATE oob_challenges SET status = 'APPROVED' WHERE id = ? AND status = 'PENDING'"
        rows_affected = db.execute_non_query(query, (challenge_id,))
        success = rows_affected > 0
        if success:
            logger.info(f"OOB challenge {challenge_id} approved")
        return success

    @staticmethod
    def reject_challenge(challenge_id: int) -> bool:
        """Rejects a pending OOB challenge."""
        query = "UPDATE oob_challenges SET status = 'REJECTED' WHERE id = ? AND status = 'PENDING'"
        rows_affected = db.execute_non_query(query, (challenge_id,))
        success = rows_affected > 0
        if success:
            logger.info(f"OOB challenge {challenge_id} rejected")
        return success
