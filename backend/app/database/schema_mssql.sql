-- SQL Server Schema for Sentinel Pay

-- Create tables if they do not exist
IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[users]') AND type in (N'U'))
BEGIN
    CREATE TABLE users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        name NVARCHAR(150) NOT NULL,
        phone NVARCHAR(50) NOT NULL UNIQUE,
        email NVARCHAR(150) NOT NULL UNIQUE,
        upi_id NVARCHAR(100) NOT NULL UNIQUE,
        persona NVARCHAR(50) NOT NULL, -- 'PRIYA', 'RAVI', 'LAKSHMI', 'GENERAL'
        device_type NVARCHAR(50) NOT NULL DEFAULT 'SMARTPHONE', -- 'SMARTPHONE', 'FEATURE_PHONE'
        pin_hash NVARCHAR(200) NULL, -- Hashed payment PIN
        oob_enabled TINYINT NOT NULL DEFAULT 0, -- Boolean: secondary trusted device active
        created_at DATETIME2 DEFAULT SYSDATETIME()
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[accounts]') AND type in (N'U'))
BEGIN
    CREATE TABLE accounts (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        balance FLOAT NOT NULL DEFAULT 0.0,
        currency NVARCHAR(10) NOT NULL DEFAULT 'INR',
        status NVARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
        CONSTRAINT FK_accounts_users FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[payees]') AND type in (N'U'))
BEGIN
    CREATE TABLE payees (
        id INT IDENTITY(1,1) PRIMARY KEY,
        owner_user_id INT NOT NULL,
        name NVARCHAR(150) NOT NULL,
        upi_id NVARCHAR(100) NOT NULL,
        phone NVARCHAR(50) NOT NULL,
        is_known TINYINT NOT NULL DEFAULT 1,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_payees_users FOREIGN KEY(owner_user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[transactions]') AND type in (N'U'))
BEGIN
    CREATE TABLE transactions (
        id INT IDENTITY(1,1) PRIMARY KEY,
        sender_user_id INT NOT NULL,
        receiver_user_id INT NULL,
        amount FLOAT NOT NULL,
        currency NVARCHAR(10) NOT NULL DEFAULT 'INR',
        status NVARCHAR(50) NOT NULL, -- 'PENDING', 'AUTHENTICATION_REQUIRED', 'PROCESSING', 'SUCCESS', 'BLOCKED', 'FAILED'
        description NVARCHAR(500),
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        completed_at DATETIME2 NULL,
        CONSTRAINT FK_transactions_sender FOREIGN KEY(sender_user_id) REFERENCES users(id),
        CONSTRAINT FK_transactions_receiver FOREIGN KEY(receiver_user_id) REFERENCES users(id)
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[devices]') AND type in (N'U'))
BEGIN
    CREATE TABLE devices (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        fingerprint_hash NVARCHAR(200) NOT NULL,
        user_agent NVARCHAR(500),
        screen_width INT,
        screen_height INT,
        timezone NVARCHAR(100),
        hardware_concurrency INT,
        trusted TINYINT NOT NULL DEFAULT 1,
        first_seen_at DATETIME2 DEFAULT SYSDATETIME(),
        last_seen_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_devices_users FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[security_indicators]') AND type in (N'U'))
BEGIN
    CREATE TABLE security_indicators (
        id INT IDENTITY(1,1) PRIMARY KEY,
        transaction_id INT NOT NULL,
        device_id INT NULL,
        sim_changed_hours FLOAT NULL,
        new_device TINYINT DEFAULT 0,
        geo_distance_km FLOAT DEFAULT 0.0,
        payee_novelty TINYINT DEFAULT 0,
        velocity_score FLOAT DEFAULT 0.0,
        remote_access_detected TINYINT DEFAULT 0,
        network_quality NVARCHAR(50) DEFAULT 'GOOD',
        screen_share_detected TINYINT DEFAULT 0,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_indicators_transactions FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
        CONSTRAINT FK_indicators_devices FOREIGN KEY(device_id) REFERENCES devices(id)
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[security_decisions]') AND type in (N'U'))
BEGIN
    CREATE TABLE security_decisions (
        id INT IDENTITY(1,1) PRIMARY KEY,
        transaction_id INT NOT NULL,
        risk_score FLOAT NOT NULL,
        threat_profile_json NVARCHAR(MAX) NOT NULL,
        dominant_threat NVARCHAR(100) NOT NULL,
        selected_factor NVARCHAR(100) NULL,
        decision NVARCHAR(100) NOT NULL,
        excluded_factors_json NVARCHAR(MAX) NOT NULL,
        counterfactuals_json NVARCHAR(MAX) NOT NULL,
        explanation NVARCHAR(1000) NULL,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_decisions_transactions FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[passkeys]') AND type in (N'U'))
BEGIN
    CREATE TABLE passkeys (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        credential_id NVARCHAR(500) NOT NULL UNIQUE,
        public_key NVARCHAR(MAX) NOT NULL,
        sign_count INT NOT NULL DEFAULT 0,
        transports NVARCHAR(200) NULL,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        last_used_at DATETIME2 NULL,
        CONSTRAINT FK_passkeys_users FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[totp_credentials]') AND type in (N'U'))
BEGIN
    CREATE TABLE totp_credentials (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL UNIQUE,
        secret_encrypted_or_protected NVARCHAR(500) NOT NULL,
        enabled TINYINT NOT NULL DEFAULT 0,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_totp_users FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[oob_challenges]') AND type in (N'U'))
BEGIN
    CREATE TABLE oob_challenges (
        id INT IDENTITY(1,1) PRIMARY KEY,
        transaction_id INT NOT NULL,
        user_id INT NOT NULL,
        challenge NVARCHAR(200) NOT NULL,
        status NVARCHAR(50) NOT NULL,
        expires_at DATETIME2 NOT NULL,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_oob_transactions FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
        CONSTRAINT FK_oob_users FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
END;

IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[auth_attempts]') AND type in (N'U'))
BEGIN
    CREATE TABLE auth_attempts (
        id INT IDENTITY(1,1) PRIMARY KEY,
        transaction_id INT NOT NULL,
        factor NVARCHAR(100) NOT NULL,
        status NVARCHAR(100) NOT NULL,
        reason NVARCHAR(500) NULL,
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT FK_attempts_transactions FOREIGN KEY(transaction_id) REFERENCES transactions(id) ON DELETE CASCADE
    );
END;

-- Indexes for performance
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = N'idx_transactions_sender' AND object_id = OBJECT_ID(N'[transactions]'))
    CREATE INDEX idx_transactions_sender ON transactions(sender_user_id);

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = N'idx_security_decisions_tx' AND object_id = OBJECT_ID(N'[security_decisions]'))
    CREATE INDEX idx_security_decisions_tx ON security_decisions(transaction_id);

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = N'idx_security_indicators_tx' AND object_id = OBJECT_ID(N'[security_indicators]'))
    CREATE INDEX idx_security_indicators_tx ON security_indicators(transaction_id);

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = N'idx_passkeys_user' AND object_id = OBJECT_ID(N'[passkeys]'))
    CREATE INDEX idx_passkeys_user ON passkeys(user_id);
