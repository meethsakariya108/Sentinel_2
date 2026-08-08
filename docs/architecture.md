# Sentinel Pay Architecture 🏛

Sentinel Pay uses a clean, separation-of-concerns architecture designed to resemble a production fintech solution. 

## 🗺 System Blueprint

```
                     ┌──────────────────────────┐
                     │     Angular Frontend     │
                     │  (3D Glassmorphism UI)   │
                     └─────────────┬────────────┘
                                   │ HTTPS REST
                                   ▼
                     ┌──────────────────────────┐
                     │   FastAPI Route Layer    │
                     │  (Payments, Auth, Demo)  │
                     └─────────────┬────────────┘
                                   │ Services Call
                                   ▼
        ┌────────────────────────────────────────────────────────┐
        │                 Core Security Engine                   │
        │  ┌────────────────────────┐  ┌──────────────────────┐  │
        │  │ Threat Profile Service │  │   Factor Selector    │  │
        │  │  (Likelihood Engine)   │  │  (Central Policy)    │  │
        │  └────────────────────────┘  └──────────────────────┘  │
        └──────────────────────────┬─────────────────────────────┘
                                   │ Database Queries
                                   ▼
                     ┌──────────────────────────┐
                     │    Database Abstraction   │
                     │ (SQLite / MS SQL Server) │
                     └──────────────────────────┘
```

---

## 💾 Core Components

### 1. Database Portability Adapter (`backend/app/database/connection.py`)
To ensure zero configuration friction while remaining ready for enterprise deployment, the database connection layer uses a dynamic adapter:
* It reads connection strings from `.env`.
* If a SQL Server driver (`pyodbc`) and address are available, it targets the SQL Server environment.
* If any connection exception occurs or config is missing, it falls back to a local SQLite database (`sentinel_pay.db`), executing schema creations and seeds instantly.
* Queries are written using standard SQL parameters (`?` syntax) mapped safely across SQLite and SQL Server database drivers.

### 2. Likelihood Threat Engine (`backend/app/services/threat_profile_service.py`)
Instead of hiding security logic inside an opaque ML model, Sentinel Pay implements a transparent, explainable **Likelihood-Table Inference Engine**.
* Receives raw contextual parameters (screen sharing flags, sim duration, geo distance, payee novelty).
* Computes contribution logs for each potential threat threat.
* Normalizes scores into probabilities summing to `1.0`.
* Risk scores are computed as `1.0 - benign_probability`.

### 3. Centralized Factor Policy (`backend/app/services/factor_selector.py`)
All security rules reside in a central policy module, mapping factors to their respective channels, assurance scores, and vulnerabilities:
* `sms_otp` ➔ SIM channel, Assurance 2, vulnerable to SIM swap / Phishing.
* `totp` ➔ DEVICE channel, Assurance 3, vulnerable to Device Compromise / Phishing.
* `passkey` ➔ DEVICE channel, Assurance 5, vulnerable to Device Compromise.
* `oob` ➔ NETWORK channel, Assurance 4, vulnerable to Network Compromise.
* `pin` ➔ KNOWLEDGE channel, Assurance 2, vulnerable to Stolen Device.

### 4. Atomic Simulated Ledger (`backend/app/services/payment_service.py`)
* **Transaction States**: `PENDING` ➔ `AUTHENTICATION_REQUIRED` ➔ `SUCCESS` / `FAILED` / `BLOCKED`.
* **Atomic Deductions**: Balances are updated *only* when the backend receives verification confirmation.
* Ledger updates are wrapped in an SQL transaction (`BEGIN TRANSACTION` ... `COMMIT`). If an instruction fails or is blocked, balances are automatically rolled back.

---

## ⚡ Production Upgrade Path

This prototype is engineered so that mock services can be upgraded to real feeds without rewriting the core business layer:

1. **Payment Orchestration**: Swap the simulated ledger updater in `PaymentService` for a real Bank ISO 20022 or UPI merchant adapter.
2. **Context Feeds**: Swap the demo indicators payload for real telecom SIM swap notifications (via CAMARA APIs), device risk feeds (like Google Play Integrity API), and geolocation IP logs.
3. **Out-of-band**: Replace the simulated push approval panel with a real FCM (Firebase Cloud Messaging) push approval flow or SMS gateway provider.
