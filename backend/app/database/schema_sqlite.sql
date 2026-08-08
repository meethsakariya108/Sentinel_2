-- SQLite Schema for Sentinel Pay

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    upi_id TEXT NOT NULL UNIQUE,
    persona TEXT NOT NULL, -- 'PRIYA', 'RAVI', 'LAKSHMI', 'GENERAL'
    device_type TEXT NOT NULL DEFAULT 'SMARTPHONE', -- 'SMARTPHONE', 'FEATURE_PHONE'
    pin_hash TEXT, -- Hashed payment PIN
    oob_enabled INTEGER NOT NULL DEFAULT 0, -- Boolean: secondary trusted device active
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    balance REAL NOT NULL DEFAULT 0.0,
    currency TEXT NOT NULL DEFAULT 'INR',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    upi_id TEXT NOT NULL,
    phone TEXT NOT NULL,
    is_known INTEGER NOT NULL DEFAULT 1, -- Boolean 0 or 1
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(owner_user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_user_id INTEGER NOT NULL,
    receiver_user_id INTEGER, -- Can be null for simulated external merchants
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    status TEXT NOT NULL, -- 'PENDING', 'AUTHENTICATION_REQUIRED', 'PROCESSING', 'SUCCESS', 'BLOCKED', 'FAILED'
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY(sender_user_id) REFERENCES users(id),
    FOREIGN KEY(receiver_user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    fingerprint_hash TEXT NOT NULL,
    user_agent TEXT,
    screen_width INTEGER,
    screen_height INTEGER,
    timezone TEXT,
    hardware_concurrency INTEGER,
    trusted INTEGER NOT NULL DEFAULT 1, -- Boolean
    first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS security_indicators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    device_id INTEGER,
    sim_changed_hours REAL,
    new_device INTEGER DEFAULT 0, -- Boolean
    geo_distance_km REAL DEFAULT 0.0,
    payee_novelty INTEGER DEFAULT 0, -- Boolean
    velocity_score REAL DEFAULT 0.0,
    remote_access_detected INTEGER DEFAULT 0, -- Boolean
    network_quality TEXT DEFAULT 'GOOD', -- 'GOOD', 'POOR'
    screen_share_detected INTEGER DEFAULT 0, -- Boolean
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
    FOREIGN KEY(device_id) REFERENCES devices(id)
);

CREATE TABLE IF NOT EXISTS security_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    risk_score REAL NOT NULL,
    threat_profile_json TEXT NOT NULL,
    dominant_threat TEXT NOT NULL,
    selected_factor TEXT, -- SMS_OTP, TOTP, PASSKEY, OOB, PIN, or None (if BLOCKED)
    decision TEXT NOT NULL, -- 'AUTHENTICATE', 'BLOCK', 'APPROVE'
    excluded_factors_json TEXT NOT NULL, -- JSON list of dicts with reasons
    counterfactuals_json TEXT NOT NULL, -- JSON list of strings
    explanation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS passkeys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    credential_id TEXT NOT NULL UNIQUE,
    public_key TEXT NOT NULL,
    sign_count INTEGER NOT NULL DEFAULT 0,
    transports TEXT, -- Comma-separated list of transports
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used_at TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS totp_credentials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    secret_encrypted_or_protected TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 0, -- Boolean
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS oob_challenges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    challenge TEXT NOT NULL,
    status TEXT NOT NULL, -- 'PENDING', 'APPROVED', 'REJECTED', 'EXPIRED'
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS auth_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    factor TEXT NOT NULL, -- 'PIN', 'TOTP', 'PASSKEY', 'OOB', 'SMS_OTP'
    status TEXT NOT NULL, -- 'SUCCESS', 'FAILED'
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE
);

-- Indexes for performance lookups
CREATE INDEX IF NOT EXISTS idx_transactions_sender ON transactions(sender_user_id);
CREATE INDEX IF NOT EXISTS idx_security_decisions_tx ON security_decisions(transaction_id);
CREATE INDEX IF NOT EXISTS idx_security_indicators_tx ON security_indicators(transaction_id);
CREATE INDEX IF NOT EXISTS idx_passkeys_user ON passkeys(user_id);
CREATE INDEX IF NOT EXISTS idx_devices_user_hash ON devices(user_id, fingerprint_hash);
