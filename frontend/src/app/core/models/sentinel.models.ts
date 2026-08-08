// TypeScript Model Interfaces for Sentinel Pay

export interface User {
  id: number;
  name: string;
  phone: string;
  email: string;
  upi_id: string;
  persona: 'PRIYA' | 'RAVI' | 'LAKSHMI' | 'GENERAL';
  device_type: 'SMARTPHONE' | 'FEATURE_PHONE';
  balance: number;
  oob_enabled: boolean;
}

export interface Account {
  id: number;
  user_id: number;
  balance: number;
  currency: string;
  status: 'ACTIVE' | 'INACTIVE';
}

export interface Payee {
  id: number;
  owner_user_id: number;
  name: string;
  upi_id: string;
  phone: string;
  is_known: boolean;
}

export interface Transaction {
  id: number;
  sender_user_id: number;
  sender_name: string;
  receiver_user_id?: number;
  receiver_name?: string;
  amount: number;
  currency: string;
  status: 'PENDING' | 'AUTHENTICATION_REQUIRED' | 'PROCESSING' | 'SUCCESS' | 'BLOCKED' | 'FAILED';
  description?: string;
  created_at: string;
  completed_at?: string;
  risk_score?: number;
  dominant_threat?: string;
  selected_factor?: string;
}

export interface SecurityIndicators {
  sim_changed_hours?: number;
  new_device?: boolean;
  geo_distance_km?: number;
  payee_novelty?: boolean;
  velocity_score?: number;
  remote_access_detected?: boolean;
  screen_share_detected?: boolean;
  network_quality?: 'GOOD' | 'POOR';
  fingerprint_hash?: string;
  user_agent?: string;
  screen_width?: number;
  screen_height?: number;
  timezone?: string;
  hardware_concurrency?: number;
}

export interface ExcludedFactor {
  factor: string;
  name: string;
  channel: string;
  reasons: string[];
}

export interface SecurityDecisionRecord {
  decision: 'AUTHENTICATE' | 'BLOCK' | 'APPROVE';
  selected_factor: 'sms_otp' | 'totp' | 'passkey' | 'oob' | 'pin' | null;
  risk_score: number;
  dominant_threat: string;
  threat_profile: {
    sim_swap: number;
    device_compromise: number;
    phishing: number;
    stolen_device: number;
    benign: number;
  };
  excluded_factors: ExcludedFactor[];
  counterfactuals: string[];
  explanation: string;
}

export interface PreparePaymentResponse {
  transaction_id: number;
  status: string;
  decision_record: SecurityDecisionRecord;
  oob_challenge?: {
    challenge: string;
    status: string;
    expires_at: string;
  };
}

export interface DemoPersona {
  name: string;
  upi_id: string;
  description: string;
  target_amount: number;
  payee_upi: string;
  payee_name: string;
  default_balance: number;
  indicators: SecurityIndicators;
}
