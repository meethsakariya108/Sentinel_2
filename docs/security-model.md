# Sentinel Pay Security Model 🛡

Traditional adaptive risk models evaluate transaction details (amount, IP address, device fingerprints) to output a single risk score between `0.0` and `1.0`. If this risk score is high, they escalate authentication strength. 

Sentinel Pay implements a multidimensional security engine based on two principles: **Threat Profiling** and **Channel Independence**.

---

## 📈 1. Threat Profile vs. Risk Score

Instead of a single risk coefficient, Sentinel Pay calculates a **Threat Profile**, representing a probability vector over distinct threats:
\[\text{Threat Profile} = \{P_{\text{sim\_swap}}, P_{\text{device\_compromise}}, P_{\text{phishing}}, P_{\text{stolen\_device}}, P_{\text{benign}}\}\]
where:
\[\sum P_i \approx 1.0\]

An overall risk score is calculated as:
\[\text{Risk Score} = 1.0 - P_{\text{benign}}\]

### Why this matters
Two transactions can have the exact same risk score (e.g. `0.85`) but require completely different authentication decisions.
* **Transaction A (SIM Swap)**: High risk of SIM swap. The SIM channel is compromised. Enforcing SMS OTP is useless since it relies on the compromised channel.
* **Transaction B (Remote Control)**: High risk of device hijack. The DEVICE channel is compromised. Enforcing a Passkey or App TOTP is useless since malware can capture the screen.

---

## 📡 2. Channel Independence

Factors are classified under four independent, out-of-band communication channels:

| Factor | Primary Channel | Vulnerable To | Assurance Level |
| :--- | :--- | :--- | :---: |
| **SMS OTP** | `SIM` | `sim_swap`, `phishing` | 2 (Medium) |
| **TOTP** | `DEVICE` | `device_compromise`, `phishing` | 3 (Medium-High) |
| **WebAuthn / Passkey** | `DEVICE` | `device_compromise` | 5 (Very High) |
| **Out-of-band (OOB)** | `NETWORK` | `network_compromise` | 4 (High) |
| **Payment PIN** | `KNOWLEDGE` | `stolen_device` | 2 (Medium) |

### Independent Selection Rule
Two factors residing on the same channel do not provide multi-factor isolation. If the DEVICE channel is suspected to be compromised (e.g., `device_compromise` probability >= 0.30), all factors on the `DEVICE` channel (Passkey, TOTP) are excluded. 

---

## ⚙ 3. Selection Algorithm

When a payment is prepared, the engine runs `select_authentication_factor()`:

```
                  ┌──────────────────────────────┐
                  │    All Enrolled Factors      │
                  └──────────────┬───────────────┘
                                 │
                  STEP 1: Threat Filter
                  Remove factors vulnerable to active
                  threats (threat probability >= 0.30)
                                 │
                                 ▼
                  STEP 2: Capability Filter
                  Remove factors the user is incapable
                  of completing (device limitation, unenrolled)
                                 │
                                 ▼
                  STEP 3: Value Assurance Filter
                  High-value transactions (>= ₹10,000)
                  require cryptographic factors (Assurance >= 4)
                                 │
                                 ▼
                  STEP 4: Sorting & Tie-Breaking
                  Sort survivors by:
                  1. Highest Assurance (descending)
                  2. Lowest Friction Seconds (ascending)
                                 │
                                 ▼
                    Selected Factor OR Block
```

---

## 🔮 4. Explainable Security & Counterfactuals

A critical requirement for trust is **explainability**. Sentinel Pay generates a **Counterfactual Explanation** for every excluded factor.

A counterfactual statement describes what change in input would make the factor available again:
* **SMS OTP exclusion**: *"SMS OTP would have been selected if the SIM had not changed recently."*
* **Passkey exclusion (Incapable)**: *"Passkey would have been selected if the user possessed a smartphone."*
* **Passkey exclusion (Compromised)**: *"Passkey would have been available if the device channel were trusted."*
* **PIN exclusion (High value)**: *"PIN is excluded because high-value transactions require cryptographic factors."*
* **Block state**: If the set of surviving factors is empty, the payment is blocked, and the system explains: *"We could not establish a safe authentication path because all factors were either compromised by the threat profile or lacked sufficient assurance."*
