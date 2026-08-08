# Sentinel Pay API Documentation 🔌

FastAPI exposes an interactive OpenAPI specification at [http://localhost:8000/docs](http://localhost:8000/docs). 

---

## 💳 Payments Router

### 1. Prepare Payment
* **Route**: `POST /api/payments/prepare`
* **Purpose**: Performs context risk assessment, determines threat profile, and selects optimal factor.
* **Payload**:
  ```json
  {
    "sender_id": 1,
    "payee_upi_id": "rahul@sentinel",
    "amount": 80000.00,
    "sim_changed_hours": 2.0,
    "new_device": true,
    "geo_distance_km": 120.0,
    "velocity_score": 0.80,
    "remote_access_detected": false,
    "screen_share_detected": false,
    "network_quality": "GOOD",
    "fingerprint_hash": "priya_device_fingerprint_hash_123"
  }
  ```
* **Response (Decision: Authenticate)**:
  ```json
  {
    "transaction_id": 14,
    "status": "AUTHENTICATION_REQUIRED",
    "decision_record": {
      "decision": "AUTHENTICATE",
      "selected_factor": "passkey",
      "risk_score": 0.87,
      "dominant_threat": "sim_swap",
      "threat_profile": { "sim_swap": 0.62, "device_compromise": 0.18, "phishing": 0.10, "stolen_device": 0.05, "benign": 0.05 },
      "excluded_factors": [
        { "factor": "sms_otp", "name": "SMS OTP", "channel": "SIM", "reasons": ["Vulnerable to sim swap"] }
      ],
      "counterfactuals": [
        "SMS OTP would have been selected if the SIM had not changed recently."
      ],
      "explanation": "Selected WebAuthn / Passkey on channel DEVICE as the optimal factor to mitigate sim swap."
    }
  }
  ```

### 2. Execute Payment
* **Route**: `POST /api/payments/execute`
* **Purpose**: Submits validation status and commits funds ledger updates.
* **Payload**:
  ```json
  {
    "transaction_id": 14,
    "auth_factor": "PASSKEY",
    "auth_success": true
  }
  ```
* **Response**:
  ```json
  {
    "success": true,
    "status": "SUCCESS",
    "transaction_id": 14,
    "amount": 80000.0,
    "completed_at": "2026-08-08 08:35:10"
  }
  ```

---

## 🔒 Authentication Factors Router

### 1. Payment PIN Verification
* **Route**: `POST /api/auth/pin/verify`
* **Payload**: `{ "user_id": 3, "pin": "999999" }`
* **Response**: `{ "success": true }`

### 2. Google Authenticator (TOTP) Setup
* **Route**: `GET /api/auth/totp/setup/{user_id}`
* **Response**:
  ```json
  {
    "secret": "ORSXG5BRGIZTINJWG44DS",
    "provisioning_uri": "otpauth://totp/Sentinel%20Pay:priya%40sentinel.com?secret=ORSXG5BRGIZTINJWG44DS&issuer=Sentinel%20Pay"
  }
  ```

### 3. Out-Of-Band (OOB) Challenge Status
* **Route**: `GET /api/auth/oob/status/{transaction_id}`
* **Response**:
  ```json
  {
    "id": 5,
    "challenge": "OOB-839210",
    "status": "PENDING",
    "expires_at": "2026-08-08 08:37:10"
  }
  ```

### 4. WebAuthn Passkey Registration Options
* **Route**: `GET /api/auth/passkey/register/options/{user_id}`
* **Response**: Standard FIDO2 WebAuthn options structure (attestation, user id buffer mapping, and server challenge string).
