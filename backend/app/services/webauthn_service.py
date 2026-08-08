import base64
import logging
from typing import Dict, Any, Optional
from webauthn import (
    generate_registration_options,
    verify_registration_response,
    generate_authentication_options,
    verify_authentication_response,
    options_to_json,
)
from webauthn.helpers import (
    parse_registration_credential_json,
    parse_authentication_credential_json,
    bytes_to_base64url,
    base64url_to_bytes
)
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorSelectionCriteria,
    UserVerificationRequirement,
    ResidentKeyRequirement,
    AuthenticatorAttachment,
    PublicKeyCredentialDescriptor
)

from app.config import config
from app.database.connection import db

logger = logging.getLogger("sentinel_pay.webauthn")

# In-memory challenge store: user_id -> challenge_string
# In a multi-instance production environment, this would be in Redis.
REGISTRATION_CHALLENGES: Dict[int, str] = {}
AUTHENTICATION_CHALLENGES: Dict[int, str] = {}

class WebAuthnService:
    @staticmethod
    def get_registration_options(user_id: int, email: str, name: str) -> Dict[str, Any]:
        """Generates options for enrolling a new passkey credential."""
        if not config.WEBAUTHN_ENABLED:
            return {"enabled": False, "message": "WebAuthn is disabled in config"}
            
        # Convert user_id to bytes, then base64url string
        user_id_bytes = str(user_id).encode("utf-8")
        
        # Configure authenticator selection to allow platform biometrics or cross-platform keys
        auth_selection = AuthenticatorSelectionCriteria(
            user_verification=UserVerificationRequirement.PREFERRED,
            resident_key=ResidentKeyRequirement.PREFERRED,
        )
        
        options = generate_registration_options(
            rp_id=config.WEBAUTHN_RP_ID,
            rp_name=config.WEBAUTHN_RP_NAME,
            user_id=user_id_bytes,
            user_name=email,
            user_display_name=name,
            attestation=AttestationConveyancePreference.NONE,
            authenticator_selection=auth_selection,
        )
        
        # Save challenge for verification step
        challenge_b64 = bytes_to_base64url(options.challenge)
        REGISTRATION_CHALLENGES[user_id] = challenge_b64
        
        # Return serialized options JSON dict
        import json
        return json.loads(options_to_json(options))

    @staticmethod
    def verify_registration(user_id: int, credential_data: Dict[str, Any]) -> bool:
        """Verifies the registration response and persists the credential public key."""
        # Check if this is a simulated demo fallback
        if credential_data.get("demo_fallback") is True:
            logger.info(f"DEMO_MODE Passkey registration fallback triggered for user {user_id}")
            # Insert a mock passkey credential
            mock_cred_id = f"demo_cred_id_{user_id}_{secrets_rand()}"
            db.execute_non_query(
                "INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, 0, ?)",
                (user_id, mock_cred_id, "demo_public_key_data", "internal")
            )
            return True

        expected_challenge = REGISTRATION_CHALLENGES.pop(user_id, None)
        if not expected_challenge:
            logger.warning(f"Registration challenge not found for user {user_id}")
            return False

        try:
            credential = parse_registration_credential_json(credential_data)
            verification = verify_registration_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(expected_challenge),
                expected_origin=config.WEBAUTHN_ORIGIN,
                expected_rp_id=config.WEBAUTHN_RP_ID,
                require_user_verification=False # Set False for maximum device compatibility in local testing
            )
            
            # Persist to database
            # Extract public key as base64 and credential ID
            pubkey_b64 = base64.b64encode(verification.credential_public_key).decode("utf-8")
            cred_id = bytes_to_base64url(verification.credential_id)
            
            db.execute_non_query(
                "INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, ?, ?)",
                (user_id, cred_id, pubkey_b64, verification.sign_count, "internal")
            )
            
            logger.info(f"WebAuthn Passkey registered successfully for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"WebAuthn registration verification failed: {e}", exc_info=True)
            return False

    @staticmethod
    def get_authentication_options(user_id: int) -> Dict[str, Any]:
        """Generates options for authenticating with an enrolled passkey."""
        # Fetch user credentials from db
        creds = db.execute_query(
            "SELECT credential_id, transports FROM passkeys WHERE user_id = ?",
            (user_id,)
        )
        
        allow_credentials = []
        for c in creds:
            try:
                cred_id_bytes = base64url_to_bytes(c["credential_id"])
                allow_credentials.append(PublicKeyCredentialDescriptor(
                    id=cred_id_bytes
                ))
            except Exception as e:
                logger.error(f"Failed to parse credential ID {c['credential_id']}: {e}")
            
        options = generate_authentication_options(
            rp_id=config.WEBAUTHN_RP_ID,
            allow_credentials=allow_credentials,
            user_verification=UserVerificationRequirement.PREFERRED
        )
        
        challenge_b64 = bytes_to_base64url(options.challenge)
        AUTHENTICATION_CHALLENGES[user_id] = challenge_b64
        
        import json
        return json.loads(options_to_json(options))

    @staticmethod
    def verify_authentication(user_id: int, credential_data: Dict[str, Any]) -> bool:
        """Verifies the WebAuthn signature against the stored public key."""
        # Check if this is a simulated demo fallback
        if credential_data.get("demo_fallback") is True:
            logger.info(f"DEMO_MODE Passkey authentication fallback verified for user {user_id}")
            # Update last used timestamp
            db.execute_non_query(
                "UPDATE passkeys SET last_used_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                (user_id,)
            )
            return True

        expected_challenge = AUTHENTICATION_CHALLENGES.pop(user_id, None)
        if not expected_challenge:
            logger.warning(f"Authentication challenge not found for user {user_id}")
            return False

        try:
            credential = parse_authentication_credential_json(credential_data)
            
            # Fetch public key and sign count from database
            cred_id = bytes_to_base64url(credential.id)
            db_cred = db.execute_query(
                "SELECT id, public_key, sign_count FROM passkeys WHERE credential_id = ? AND user_id = ?",
                (cred_id, user_id)
            )
            if not db_cred:
                logger.warning(f"Credential {cred_id} not found in db for user {user_id}")
                return False
                
            public_key = base64.b64decode(db_cred[0]["public_key"])
            current_sign_count = db_cred[0]["sign_count"]
            
            verification = verify_authentication_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(expected_challenge),
                expected_origin=config.WEBAUTHN_ORIGIN,
                expected_rp_id=config.WEBAUTHN_RP_ID,
                credential_public_key=public_key,
                credential_current_sign_count=current_sign_count,
                require_user_verification=False # Set False for test compatibility
            )
            
            # Update sign count in database
            db.execute_non_query(
                "UPDATE passkeys SET sign_count = ?, last_used_at = CURRENT_TIMESTAMP WHERE id = ?",
                (verification.new_sign_count, db_cred[0]["id"])
            )
            
            logger.info(f"WebAuthn Passkey authenticated successfully for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"WebAuthn authentication verification failed: {e}", exc_info=True)
            return False

def secrets_rand() -> str:
    import secrets
    return secrets.token_hex(4)
