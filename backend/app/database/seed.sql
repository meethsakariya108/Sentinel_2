-- Seed Data for Sentinel Pay

-- USERS
-- Priya Sharma: Persona with SIM swap scenario
-- Ravi Mehta: Persona with Remote access scenario
-- Lakshmi Patel: Persona with Inclusion scenario (Feature Phone)
-- Rahul Mehta, Aarav Enterprises, Mom: Receivers

-- NOTE: The actual seed is executed via Python to handle PIN hashing and cross-platform compatibility, 
-- but this SQL file serves as a reference.

INSERT INTO users (name, phone, email, upi_id, persona, device_type) VALUES 
('Priya Sharma', '+919876543210', 'priya@sentinel.com', 'priya@sentinel', 'PRIYA', 'SMARTPHONE'),
('Ravi Mehta', '+918765432109', 'ravi@sentinel.com', 'ravi@sentinel', 'RAVI', 'SMARTPHONE'),
('Lakshmi Patel', '+917654321098', 'lakshmi@sentinel.com', 'lakshmi@sentinel', 'LAKSHMI', 'FEATURE_PHONE'),
('Rahul Mehta', '+916543210987', 'rahul@sentinel.com', 'rahul@sentinel', 'GENERAL', 'SMARTPHONE'),
('Aarav Enterprises', '+915432109876', 'aarav@sentinel.com', 'aarav@sentinel', 'GENERAL', 'SMARTPHONE'),
('Mom', '+914321098765', 'mom@sentinel.com', 'mom@sentinel', 'GENERAL', 'SMARTPHONE');

-- ACCOUNTS (Matches the user IDs from above)
-- Priya balance: 1,24,580
-- Ravi balance: 76,400
-- Lakshmi balance: 18,250
INSERT INTO accounts (user_id, balance, currency, status) VALUES 
(1, 124580.00, 'INR', 'ACTIVE'),
(2, 76400.00, 'INR', 'ACTIVE'),
(3, 18250.00, 'INR', 'ACTIVE'),
(4, 50000.00, 'INR', 'ACTIVE'),
(5, 100000.00, 'INR', 'ACTIVE'),
(6, 25000.00, 'INR', 'ACTIVE');

-- PAYEES
-- Priya's payees (Rahul Mehta - new payee)
-- Ravi's payees (Aarav Enterprises - known payee)
-- Lakshmi's payees (Mom - known payee)
INSERT INTO payees (owner_user_id, name, upi_id, phone, is_known) VALUES 
(1, 'Rahul Mehta', 'rahul@sentinel', '+916543210987', 0),
(2, 'Aarav Enterprises', 'aarav@sentinel', '+915432109876', 1),
(3, 'Mom', 'mom@sentinel', '+914321098765', 1);

-- DEVICES
-- Seed devices for Priya and Ravi (trusted)
INSERT INTO devices (user_id, fingerprint_hash, user_agent, screen_width, screen_height, timezone, hardware_concurrency, trusted) VALUES 
(1, 'priya_device_fingerprint_hash_123', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)', 390, 844, 'Asia/Kolkata', 6, 1),
(2, 'ravi_device_fingerprint_hash_456', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 1920, 1080, 'Asia/Kolkata', 8, 1);

-- PASSKEYS
-- Priya has an enrolled passkey
-- Ravi has an enrolled passkey
INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES 
(1, 'mock_cred_priya_123', 'mock_pubkey_priya_data', 0, 'internal'),
(2, 'mock_cred_ravi_456', 'mock_pubkey_ravi_data', 0, 'internal');

-- TOTP CREDENTIALS
-- Priya has TOTP enabled (seed secret: PRIYA777TOTP777SECRET)
-- Ravi has TOTP enabled (seed secret: RAVI888TOTP888SECRET)
INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES 
(1, 'ORSXG5BRGIZTINJWG44DS', 1), -- Base32 encoded secrets
(2, 'MJXW6ZDFPEQHO33SN5TGC', 1);
