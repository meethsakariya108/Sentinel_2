import logging
from typing import Dict, Any, List

logger = logging.getLogger("sentinel_pay.factor_selector")

# Centralized Factor Policy
FACTOR_POLICY = {
    "sms_otp": {
        "name": "SMS OTP",
        "channel": "SIM",
        "assurance": 2,
        "friction_seconds": 20,
        "vulnerable_to": ["sim_swap", "phishing"]
    },
    "totp": {
        "name": "TOTP",
        "channel": "DEVICE",
        "assurance": 3,
        "friction_seconds": 15,
        "vulnerable_to": ["device_compromise", "phishing"]
    },
    "passkey": {
        "name": "WebAuthn / Passkey",
        "channel": "DEVICE",
        "assurance": 5,
        "friction_seconds": 8,
        "vulnerable_to": ["device_compromise"]
    },
    "oob": {
        "name": "Out-of-band Verification",
        "channel": "NETWORK",
        "assurance": 4,
        "friction_seconds": 30,
        "vulnerable_to": ["network_compromise"]
    },
    "pin": {
        "name": "Payment PIN",
        "channel": "KNOWLEDGE",
        "assurance": 2,
        "friction_seconds": 10,
        "vulnerable_to": ["stolen_device"]
    }
}

class FactorSelector:
    @staticmethod
    def select_authentication_factor(
        transaction: Dict[str, Any],
        user_capabilities: Dict[str, bool],
        indicators: Dict[str, Any],
        threat_profile: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Implements the core adaptive factor selection.
        
        Args:
            transaction: Dict containing amount, payee details.
            user_capabilities: Dict showing which factors are enrolled (passkey, totp, oob, pin, etc.)
            indicators: Raw browser/backend indicators.
            threat_profile: The inferred probabilities for threats.
            
        Returns:
            Dict containing final decision ('AUTHENTICATE' or 'BLOCK' or 'APPROVE'),
            selected_factor, threat_profile, risk_score, excluded_factors list, and counterfactuals list.
        """
        amount = float(transaction.get("amount", 0.0))
        dominant_threat = max(threat_profile, key=threat_profile.get)
        risk_score = round(1.0 - threat_profile.get("benign", 0.0), 2)
        
        # Determine active threats (probability >= 0.30, except benign)
        active_threats = [t for t, p in threat_profile.items() if t != "benign" and p >= 0.30]
        
        excluded_factors = []
        counterfactuals = {}
        
        # Step 1: Initialize all factors from policy
        survivors = list(FACTOR_POLICY.keys())
        
        # Security Policy: High value payments (>= ₹10,000) require high-assurance factors (assurance >= 4)
        is_high_value = amount >= 10000.0
        
        for factor_id, policy in FACTOR_POLICY.items():
            exclusion_reasons = []
            
            # Step 2: Remove factors compromised by active threats
            compromised_by = [threat for threat in active_threats if threat in policy["vulnerable_to"]]
            if compromised_by:
                reasons = [f"Vulnerable to {threat.replace('_', ' ')}" for threat in compromised_by]
                exclusion_reasons.extend(reasons)
                
                # Setup specific counterfactual based on threat
                if "sim_swap" in compromised_by and factor_id == "sms_otp":
                    counterfactuals[factor_id] = "SMS OTP would have been selected if the SIM had not changed recently."
                elif "device_compromise" in compromised_by:
                    if factor_id == "passkey":
                        counterfactuals[factor_id] = "Passkey would have been available if the device channel were trusted."
                    elif factor_id == "totp":
                        counterfactuals[factor_id] = "TOTP would have been available if the device channel were trusted."
                elif "stolen_device" in compromised_by and factor_id == "pin":
                    counterfactuals[factor_id] = "PIN would have been available if the device was not suspected to be stolen."
                elif "phishing" in compromised_by:
                    counterfactuals[factor_id] = f"{policy['name']} was excluded due to active phishing risk."

            # Step 3: Remove factors the user cannot complete (Capabilities)
            has_capability = user_capabilities.get(factor_id, False)
            # WebAuthn/Passkey also requires SMARTPHONE device type
            if factor_id == "passkey" and indicators.get("device_type") == "FEATURE_PHONE":
                has_capability = False
                exclusion_reasons.append("Unavailable on feature phones")
                counterfactuals[factor_id] = "Passkey would have been selected if the user possessed a smartphone."
            elif not has_capability and factor_id not in counterfactuals:
                exclusion_reasons.append("Factor not enrolled or supported")
                if factor_id == "passkey":
                    counterfactuals[factor_id] = "Passkey would have been selected if this account had an enrolled passkey."
                elif factor_id == "totp":
                    counterfactuals[factor_id] = "TOTP would have been available if TOTP was set up."
                elif factor_id == "oob":
                    counterfactuals[factor_id] = "Out-of-band verification would have been available if a trusted second device was registered."
                elif factor_id == "pin":
                    counterfactuals[factor_id] = "PIN would have been available if a payment PIN was set up."

            # Step 4: Apply channel independence & assurance levels
            if is_high_value and policy["assurance"] < 4:
                exclusion_reasons.append(f"Insufficient assurance level ({policy['assurance']}) for high-value payment")
                if factor_id not in counterfactuals:
                    counterfactuals[factor_id] = f"{policy['name']} is excluded because high-value transactions require cryptographic factors."

            # If there are exclusion reasons, remove from survivors and document
            if exclusion_reasons:
                if factor_id in survivors:
                    survivors.remove(factor_id)
                excluded_factors.append({
                    "factor": factor_id,
                    "name": policy["name"],
                    "channel": policy["channel"],
                    "reasons": exclusion_reasons
                })

        # Step 5: Rank survivors by assurance (descending), tie-break by friction_seconds (ascending)
        final_selected = None
        decision = "AUTHENTICATE"
        
        # If transaction is entirely benign and low risk, and amount is small, we could auto-approve,
        # but the prompt says: "Lakshmi: PIN should be available. Expected result: APPROVED (after entering PIN)".
        # So we always require authentication for security ledger transactions, which is standard.
        
        if survivors:
            # Sort survivors
            # Primary key: assurance (higher is better -> negative for descending sort)
            # Secondary key: friction_seconds (lower is better)
            survivors.sort(key=lambda fid: (-FACTOR_POLICY[fid]["assurance"], FACTOR_POLICY[fid]["friction_seconds"]))
            final_selected = survivors[0]
        else:
            decision = "BLOCK"
            final_selected = None
            
        # Compile counterfactuals list from remaining excluded factors
        final_counterfactuals_list = []
        for factor_id in FACTOR_POLICY.keys():
            if factor_id in counterfactuals:
                final_counterfactuals_list.append(counterfactuals[factor_id])
            elif factor_id in survivors:
                # For surviving factors that weren't selected
                if final_selected and FACTOR_POLICY[factor_id]["assurance"] < FACTOR_POLICY[final_selected]["assurance"]:
                    final_counterfactuals_list.append(
                        f"{FACTOR_POLICY[factor_id]['name']} was bypassed in favor of the higher-assurance {FACTOR_POLICY[final_selected]['name']}."
                    )
                elif final_selected and FACTOR_POLICY[factor_id]["friction_seconds"] > FACTOR_POLICY[final_selected]["friction_seconds"]:
                    final_counterfactuals_list.append(
                        f"{FACTOR_POLICY[factor_id]['name']} was bypassed in favor of the lower-friction {FACTOR_POLICY[final_selected]['name']}."
                    )

        # Output decision record details
        explanation = ""
        if decision == "BLOCK":
            explanation = "We could not establish a safe authentication path because all factors were either compromised by the threat profile or lacked sufficient assurance."
        else:
            explanation = f"Selected {FACTOR_POLICY[final_selected]['name']} on channel {FACTOR_POLICY[final_selected]['channel']} as the optimal factor to mitigate {dominant_threat.replace('_', ' ')}."

        return {
            "decision": decision,
            "selected_factor": final_selected,
            "risk_score": risk_score,
            "dominant_threat": dominant_threat,
            "threat_profile": threat_profile,
            "excluded_factors": excluded_factors,
            "counterfactuals": final_counterfactuals_list,
            "explanation": explanation
        }
