import hashlib
import os
import base64
import logging
from app.database.connection import db

logger = logging.getLogger("sentinel_pay.pin_service")

class PinService:
    @staticmethod
    def hash_pin(pin: str) -> str:
        """Generates a secure PBKDF2 hash of a PIN with a random salt."""
        salt = os.urandom(16)
        key = hashlib.pbkdf2_hmac('sha256', pin.encode('utf-8'), salt, 100000)
        
        salt_b64 = base64.b64encode(salt).decode('utf-8')
        key_b64 = base64.b64encode(key).decode('utf-8')
        
        return f"{salt_b64}:{key_b64}"

    @staticmethod
    def verify_pin(pin: str, hashed_pin: str) -> bool:
        """Verifies a PIN against a secure PBKDF2 hash."""
        try:
            salt_b64, key_b64 = hashed_pin.split(':')
            salt = base64.b64decode(salt_b64)
            stored_key = base64.b64decode(key_b64)
            
            new_key = hashlib.pbkdf2_hmac('sha256', pin.encode('utf-8'), salt, 100000)
            return new_key == stored_key
        except Exception as e:
            logger.error(f"Error verifying PIN: {e}")
            return False

    @staticmethod
    def verify_user_pin(user_id: int, pin: str) -> bool:
        """
        Fetches the user's PIN from the database and verifies it.
        """
        result = db.execute_query("SELECT pin_hash FROM users WHERE id = ?", (user_id,))
        if not result or not result[0]["pin_hash"]:
            return False
        return PinService.verify_pin(pin, result[0]["pin_hash"])
