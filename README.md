# Sentinel Pay 🛡

> **"The strongest factor and the appropriate factor are not the same thing."**

Sentinel Pay is a professional, high-fidelity full-stack fintech and payment prototype showcasing an adaptive, threat-aware risk authentication engine. 

Traditional adaptive authentication escalates verification strength upwards (e.g., PIN ➔ OTP ➔ biometric) when risk increases. Sentinel Pay moves **sideways**: it analyzes context indicators, generates a multidimensional threat profile, and selects the authentication factor whose failure mode is **least related** to the detected threat (enforcing channel independence and capability constraints).

---

## ⚡ Quick Demo Scenarios (Deterministic)

To showcase the security engine's intelligence without setup friction, you can toggle between three pre-configured personas in the **Profile** tab.

### 1. Priya Sharma (SIM Swap scenario)
* **Context**: SIM card changed 2 hours ago, new device, large geo-jump from normal location.
* **Amount**: ₹80,000 to Rahul Mehta (new payee).
* **Expected Result**: Inferred threat is **SIM Swap** (62% probability). The SMS OTP factor is excluded (vulnerable to SIM swap). The engine selects **WebAuthn / Passkey** (DEVICE channel) as it is independent. If authentication is cancelled/fails, the ledger remains untouched and the payment is **BLOCKED**.

### 2. Ravi Mehta (Remote Access malware scenario)
* **Context**: Screen sharing active, remote control session detected.
* **Amount**: ₹45,000 to Aarav Enterprises.
* **Expected Result**: Inferred threat is **Device Compromise** (58% probability). Device-bound factors (Passkeys, TOTP) are excluded. The engine escalates to **Out-of-band push (OOB)** on the NETWORK channel. Approving the request from the secondary trusted device panel completes the payment.

### 3. Lakshmi Patel (Financial Inclusion scenario)
* **Context**: Low-value transaction on a legacy feature phone.
* **Amount**: ₹2,000 to Mom (known payee).
* **Expected Result**: Inferred threat is **Benign** (81% probability). Passkeys/biometrics are filtered out because a feature phone is incapable. The engine selects **Payment PIN** (knowledge channel) as a low-friction compatible factor. Payment is **APPROVED** after PIN entry.

---

## 🏗 Technology Stack

### Backend
* **Python 3.13** + **FastAPI**: REST API layer.
* **WebAuthn (python-webauthn)**: Real WebAuthn options generation and signature verification.
* **PyOTP**: Real Google Authenticator TOTP token provisioning and validation.
* **SQLite / SQL Server**: Dual-engine database adapter. Falls back to SQLite (`sentinel_pay.db`) if no SQL Server credentials are provided.

### Frontend
* **Angular 20**: Standalone components, Signals for state management, lazy loading, and routing.
* **CSS 3D Glassmorphism**: Translucent cards, backdrop blurs, glowing indicators, and GPU-friendly micro-animations.

---

## 🚀 Getting Started

### Prerequisites
* Python 3.13+
* Node.js v22+
* Google Chrome, Microsoft Edge, or Safari (supporting localhost WebAuthn/Passkeys)

### Backend Installation & Setup

1. Navigate to the backend folder:
   ```bash
   cd sentinel-pay/backend
   ```
2. Install pip dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Initialize the environment configuration. Copy the example file to `.env`:
   ```bash
   copy .env.example .env
   ```
4. Run the FastAPI development server:
   ```bash
   python -m uvicorn app.main:app --reload --port 8000
   ```
   *FastAPI automatically runs migrations and seeds the SQLite database (`sentinel_pay.db`) on startup.*
   *Verify API status at: [http://localhost:8000/api/health](http://localhost:8000/api/health)*

### Frontend Installation & Setup

1. Navigate to the frontend folder:
   ```bash
   cd sentinel-pay/frontend
   ```
2. Launch the Angular CLI development server:
   ```bash
   npm run start
   ```
3. Open your browser and navigate to: [http://localhost:4200](http://localhost:4200)

---

## 🧪 Running Automated Tests

A comprehensive integration test suite verifies the threat inference table, factor selector rules, channel independence filters, and atomic ledger safety.

To run the backend tests:
1. Navigate to `sentinel-pay/backend`.
2. Run `pytest`:
   ```bash
   pytest app/tests/test_sentinel_pay.py -v
   ```

---

## 🛡 Disclaimer
*This application is a hackathon prototype. It uses a simulated internal payment ledger and does not connect to real banking APIs, UPI networks, SMS gateways, or telecom carriers.*
