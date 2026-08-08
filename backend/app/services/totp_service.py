import pyotp
import logging
from app.database.connection import db

logger = logging.getLogger("sentinel_pay.totp_service")

class TotpService:
    @staticmethod
    def get_user_totp_credential(user_id: int) -> dict:
        """Fetches the TOTP credential for the user from the database."""
        result = db.execute_query(
            "SELECT id, secret_encrypted_or_protected, enabled FROM totp_credentials WHERE user_id = ?",
            (user_id,)
        )
        return result[0] if result else None

    @staticmethod
    def generate_totp_setup(user_id: int, email: str) -> dict:
        """
        Generates a new TOTP secret and provisioning URI for setup.
        Inserts or updates the credentials table.
        """
        secret = pyotp.random_base32()
        totp = pyotp.totp.TOTP(secret)
        provisioning_uri = totp.provisioning_uri(name=email, issuer_name="Sentinel Pay")
        
        # Check if credential already exists
        existing = TotpService.get_user_totp_credential(user_id)
        if existing:
            db.execute_non_query(
                "UPDATE totp_credentials SET secret_encrypted_or_protected = ?, enabled = 0 WHERE user_id = ?",
                (secret, user_id)
            )
        else:
            db.execute_non_query(
                "INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES (?, ?, 0)",
                (user_id, secret)
            )
            
        return {
            "secret": secret,
            "provisioning_uri": provisioning_uri
        }

    @staticmethod
    def enable_totp(user_id: int, code: str) -> bool:
        """Verifies the setup token and enables TOTP for the user if valid."""
        cred = TotpService.get_user_totp_credential(user_id)
        if not cred:
            return False
            
        secret = cred["secret_encrypted_or_protected"]
        totp = pyotp.totp.TOTP(secret)
        if totp.verify(code, valid_window=1):
            db.execute_non_query(
                "UPDATE totp_credentials SET enabled = 1 WHERE user_id = ?",
                (user_id,)
            )
            return True
        return False

    @staticmethod
    def verify_totp_token(user_id: int, token: str) -> bool:
        """Verifies a TOTP token against the user's secret."""
        cred = TotpService.get_user_totp_credential(user_id)
        if not cred or not cred["enabled"]:
            logger.warning(f"TOTP verification failed: credential not found or not enabled for user {user_id}")
            return False
            
        secret = cred["secret_encrypted_or_protected"]
        totp = pyotp.totp.TOTP(secret)
        # Check current, previous, and next interval for clock drift tolerance (valid_window=1)
        result = totp.verify(token, valid_window=1)
        if result:
            logger.info(f"TOTP successfully verified for user {user_id}")
        else:
            logger.warning(f"Invalid TOTP token supplied for user {user_id}")
        return result
