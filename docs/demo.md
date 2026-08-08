# Sentinel Pay Demo Manual 🚀

This walkthrough is designed for hackathon judges to verify the three core axes of Sentinel Pay: Fraud Prevention, Adaptive Factor Selection, and User Inclusion.

---

## 👩‍💻 Scenario 1: Priya Sharma (SIM Swap Fraud)

### 🎯 Objective
Show that a SIM swap threat renders SMS OTP compromised. The system bypasses SMS OTP and enforces WebAuthn Passkeys. 

### 🚶‍♂️ Steps
1. Navigate to the **Profile** tab. Click **Priya Sharma (SIM Swap)**.
   * *Under the hood: The database resets Priya's balance to ₹1,24,580.00 and seeds active indicators: SIM changed 2 hours ago, new device, geo jump.*
2. Go to the **Home** tab. Verify the available balance is ₹1,24,580.00.
3. Click **Send Money**. 
4. Select **Rahul Mehta** (marked as "NEW PAYEE" in the list).
5. Enter **₹80,000**. Click **Continue** ➔ **Pay Securely**.
6. **Watch the Security Transition**: The glowing shield animation runs, indicating context indicators are being processed.
7. **Inspect the Decision**: 
   * The modal displays: *"WebAuthn / Passkey required"*.
   * Click **Why this verification?** to expand the security audit details.
   * See the threat graph: **SIM SWAP** is dominant at **62%**.
   * Review exclusions: **SMS OTP** is excluded. Hover details explain: *"Vulnerable to sim swap"*.
   * Read the counterfactual explanation: *"SMS OTP would have been selected if the SIM had not changed recently."*
8. **Authenticate**:
   * Click **Use Device Passkey** to trigger browser-native WebAuthn enrollment prompts, or click **Simulate Passkey Auth (Demo Fallback)**.
   * Verify the **Payment Successful** page shows the funds transferred.
   * *Or*, close/cancel the authentication to see the reassuring **Payment Blocked** screen, showing that the ledger was *not* debited.

---

## 👨‍💻 Scenario 2: Ravi Mehta (Remote-Access Malware)

### 🎯 Objective
Show that device-bound factors (Passkeys, TOTP) are vulnerable when malware has remote-access or screen-sharing capabilities. The system escalates to an out-of-band network channel.

### 🚶‍♂️ Steps
1. Go to the **Profile** tab. Click **Ravi Mehta (Remote Access)**.
   * *Under the hood: Resets Ravi's balance to ₹76,400.00, seeds remote access active, screen share active.*
2. Go to **Home**, verify the balance is ₹76,400.00.
3. Click **Send Money** ➔ select **Aarav Enterprises** ➔ enter **₹45,000** ➔ **Pay Securely**.
4. **Watch the Security Transition**. 
5. **Inspect the Decision**:
   * The modal displays: *"Verifying trusted device (OOB)"*.
   * Expand **Why this verification?**.
   * See the threat graph: **DEVICE COMPROMISE** is dominant at **58%**.
   * Review exclusions: **Passkey** and **TOTP** are excluded. Hover details explain: *"Vulnerable to device compromise"*.
   * Read the counterfactual: *"TOTP would have been available if the device channel were trusted."*
6. **Authorize Out-of-band**:
   * On the dashboard, scroll down to the **Trusted Device (Simulated)** developer console.
   * Click **Approve Transaction**.
   * Watch the payment automatically execute, redirecting you to **Payment Successful** page.

---

## 👩‍🦳 Scenario 3: Lakshmi Patel (Financial Inclusion)

### 🎯 Objective
Show that a user on a legacy feature phone (lacking passkey or biometric capabilities) but transacting in a benign context is *not* locked out. The system adapts to her capabilities, choosing the low-friction Payment PIN.

### 🚶‍♂️ Steps
1. Go to **Profile** ➔ click **Lakshmi Patel (Financial Inclusion)**.
   * *Under the hood: Resets Lakshmi's balance to ₹18,250.00, flags device_type as FEATURE_PHONE.*
2. Go to **Home**, verify balance is ₹18,250.00.
3. Click **Send Money** ➔ select **Mom** ➔ enter **₹2,000** ➔ **Pay Securely**.
4. **Watch the Security Transition**.
5. **Inspect the Decision**:
   * The modal displays: *"Enter Payment PIN"*.
   * Expand **Why this verification?**.
   * See the threat graph: **BENIGN** is dominant at **81%**.
   * Review exclusions: **Passkey** is excluded. Hover details explain: *"Unavailable on feature phones"*.
   * Read the counterfactual: *"Passkey would have been selected if the user possessed a smartphone."*
6. **Authenticate**:
   * Type Lakshmi's payment PIN: **`999999`**.
   * Watch the payment complete successfully, showing Lakshmi's balance decremented to ₹16,250.00.
