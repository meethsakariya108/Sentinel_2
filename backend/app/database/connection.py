import os
import sqlite3
import hashlib
import base64
import logging
from contextlib import contextmanager
from app.config import config

logger = logging.getLogger("sentinel_pay.database")

# Self-contained PIN hashing helper to avoid circular imports during seeding
def seed_hash_pin(pin: str) -> str:
    salt = b"sentinel_salt_123" # Deterministic salt for seeding consistency
    key = hashlib.pbkdf2_hmac('sha256', pin.encode('utf-8'), salt, 100000)
    salt_b64 = base64.b64encode(salt).decode('utf-8')
    key_b64 = base64.b64encode(key).decode('utf-8')
    return f"{salt_b64}:{key_b64}"

class DatabaseManager:
    def __init__(self):
        self.is_sqlite = True
        self.db_path = config.SQLITE_DB_PATH
        self.use_mssql = False
        
        if config.DB_SERVER:
            self.use_mssql = True
            logger.info("SQL Server configured. Testing connection...")
            # We will test connection on first checkout, fallback to SQLite if it fails
            
    def _get_mssql_conn_string(self):
        # Build pyodbc connection string
        conn_str = f"DRIVER={{{config.DB_DRIVER}}};SERVER={config.DB_SERVER};PORT={config.DB_PORT};DATABASE={config.DB_NAME};"
        if config.DB_USER and config.DB_PASSWORD:
            conn_str += f"UID={config.DB_USER};PWD={config.DB_PASSWORD};"
        else:
            conn_str += "Trusted_Connection=yes;"
        return conn_str

    @contextmanager
    def get_connection(self):
        conn = None
        if self.use_mssql:
            try:
                import pyodbc
                conn_str = self._get_mssql_conn_string()
                conn = pyodbc.connect(conn_str, timeout=5)
                self.is_sqlite = False
                yield conn
                return
            except Exception as e:
                logger.error(f"Failed to connect to SQL Server: {e}. Falling back to SQLite.")
                self.use_mssql = False # Disable SQL Server for future attempts
        
        # SQLite Connection
        self.is_sqlite = True
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.close()

    def execute_query(self, query: str, params: tuple = ()) -> list:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            
            # Fetch column names
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                result = []
                for row in rows:
                    result.append(dict(zip(columns, row)))
                return result
            return []

    def execute_non_query(self, query: str, params: tuple = ()) -> int:
        """Executes INSERT, UPDATE, DELETE and returns lastrowid or rows affected."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            if self.is_sqlite:
                return cursor.lastrowid
            else:
                # SQL Server doesn't have lastrowid, we would use SELECT SCOPE_IDENTITY()
                # But we return rowcount as affected rows
                return cursor.rowcount

    def execute_transaction(self, queries_with_params: list) -> bool:
        """Runs multiple queries inside a single database transaction."""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                for query, params in queries_with_params:
                    cursor.execute(query, params)
                conn.commit()
                return True
            except Exception as e:
                conn.rollback()
                logger.error(f"Transaction failed, rolled back: {e}")
                raise e

    def initialize_database(self):
        """Initializes tables and seeds them if empty."""
        logger.info("Initializing database...")
        
        # Check connection type and run appropriate schema
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if self.is_sqlite:
                schema_file = config.BASE_DIR / "app" / "database" / "schema_sqlite.sql"
                logger.info(f"Loading SQLite schema from {schema_file}")
                with open(schema_file, "r") as f:
                    schema_sql = f.read()
                cursor.executescript(schema_sql)
            else:
                schema_file = config.BASE_DIR / "app" / "database" / "schema_mssql.sql"
                logger.info(f"Loading SQL Server schema from {schema_file}")
                with open(schema_file, "r") as f:
                    schema_sql = f.read()
                # Run batch-by-batch in SQL Server
                batches = schema_sql.split("GO")
                for batch in batches:
                    if batch.strip():
                        cursor.execute(batch)
            conn.commit()
            
        # Seed database if no users exist
        users = self.execute_query("SELECT COUNT(*) as count FROM users")
        if users and users[0]["count"] == 0:
            logger.info("Seeding initial data...")
            self.seed_data()
        else:
            logger.info("Database already seeded.")

    def seed_data(self):
        # We write explicit insert queries here to ensure consistency and correct hashes
        try:
            # 1. Insert Users
            # We seed with explicit columns and retrieve IDs to seed related tables
            priya_pin = seed_hash_pin("123456")
            ravi_pin = seed_hash_pin("111111")
            lakshmi_pin = seed_hash_pin("999999")
            
            queries = [
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Priya Sharma", "+919876543210", "priya@sentinel.com", "priya@sentinel", "PRIYA", "SMARTPHONE", priya_pin, 0)),
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Ravi Mehta", "+918765432109", "ravi@sentinel.com", "ravi@sentinel", "RAVI", "SMARTPHONE", ravi_pin, 1)),
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Lakshmi Patel", "+917654321098", "lakshmi@sentinel.com", "lakshmi@sentinel", "LAKSHMI", "FEATURE_PHONE", lakshmi_pin, 0)),
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Rahul Mehta", "+916543210987", "rahul@sentinel.com", "rahul@sentinel", "GENERAL", "SMARTPHONE", priya_pin, 0)),
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Aarav Enterprises", "+915432109876", "aarav@sentinel.com", "aarav@sentinel", "GENERAL", "SMARTPHONE", priya_pin, 0)),
                ("INSERT INTO users (name, phone, email, upi_id, persona, device_type, pin_hash, oob_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 ("Mom", "+914321098765", "mom@sentinel.com", "mom@sentinel", "GENERAL", "SMARTPHONE", priya_pin, 0))
            ]
            self.execute_transaction(queries)
            
            # Fetch User IDs (Priya=1, Ravi=2, Lakshmi=3, Rahul=4, Aarav=5, Mom=6)
            db_users = self.execute_query("SELECT id, name FROM users ORDER BY id")
            user_ids = {u["name"]: u["id"] for u in db_users}
            
            priya_id = user_ids["Priya Sharma"]
            ravi_id = user_ids["Ravi Mehta"]
            lakshmi_id = user_ids["Lakshmi Patel"]
            rahul_id = user_ids["Rahul Mehta"]
            aarav_id = user_ids["Aarav Enterprises"]
            mom_id = user_ids["Mom"]
            
            # 2. Insert Accounts
            acc_queries = [
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (priya_id, 124580.00, 'INR', 'ACTIVE')),
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (ravi_id, 76400.00, 'INR', 'ACTIVE')),
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (lakshmi_id, 18250.00, 'INR', 'ACTIVE')),
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (rahul_id, 50000.00, 'INR', 'ACTIVE')),
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (aarav_id, 100000.00, 'INR', 'ACTIVE')),
                ("INSERT INTO accounts (user_id, balance, currency, status) VALUES (?, ?, ?, ?)", (mom_id, 25000.00, 'INR', 'ACTIVE'))
            ]
            
            # 3. Insert Payees
            payee_queries = [
                ("INSERT INTO payees (owner_user_id, name, upi_id, phone, is_known) VALUES (?, ?, ?, ?, ?)", (priya_id, 'Rahul Mehta', 'rahul@sentinel', '+916543210987', 0)),
                ("INSERT INTO payees (owner_user_id, name, upi_id, phone, is_known) VALUES (?, ?, ?, ?, ?)", (ravi_id, 'Aarav Enterprises', 'aarav@sentinel', '+915432109876', 1)),
                ("INSERT INTO payees (owner_user_id, name, upi_id, phone, is_known) VALUES (?, ?, ?, ?, ?)", (lakshmi_id, 'Mom', 'mom@sentinel', '+914321098765', 1))
            ]
            
            # 4. Insert Devices
            device_queries = [
                ("INSERT INTO devices (user_id, fingerprint_hash, user_agent, screen_width, screen_height, timezone, hardware_concurrency, trusted) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (priya_id, 'priya_device_fingerprint_hash_123', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)', 390, 844, 'Asia/Kolkata', 6, 1)),
                ("INSERT INTO devices (user_id, fingerprint_hash, user_agent, screen_width, screen_height, timezone, hardware_concurrency, trusted) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (ravi_id, 'ravi_device_fingerprint_hash_456', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36', 1920, 1080, 'Asia/Kolkata', 8, 1))
            ]
            
            # 5. Insert Passkeys (Seed mock passkeys so they appear in security center)
            # WebAuthn credential public key has specific formats in prod, we seed text here
            passkey_queries = [
                ("INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, ?, ?)", (priya_id, 'mock_cred_priya_123', 'mock_pubkey_priya_data', 0, 'internal')),
                ("INSERT INTO passkeys (user_id, credential_id, public_key, sign_count, transports) VALUES (?, ?, ?, ?, ?)", (ravi_id, 'mock_cred_ravi_456', 'mock_pubkey_ravi_data', 0, 'internal'))
            ]
            
            # 6. Insert TOTP Credentials
            totp_queries = [
                ("INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES (?, ?, ?)", (priya_id, 'ORSXG5BRGIZTINJWG44DS', 1)),
                ("INSERT INTO totp_credentials (user_id, secret_encrypted_or_protected, enabled) VALUES (?, ?, ?)", (ravi_id, 'MJXW6ZDFPEQHO33SN5TGC', 1))
            ]
            
            # 7. Seed initial transactions for history (Successful past payments)
            tx_queries = [
                ("INSERT INTO transactions (sender_user_id, receiver_user_id, amount, currency, status, description, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now', '-2 days'), datetime('now', '-2 days'))", (priya_id, rahul_id, 1500.0, 'INR', 'SUCCESS', 'Dinner split')),
                ("INSERT INTO transactions (sender_user_id, receiver_user_id, amount, currency, status, description, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now', '-5 days'), datetime('now', '-5 days'))", (ravi_id, aarav_id, 5000.0, 'INR', 'SUCCESS', 'Office supplies')),
                ("INSERT INTO transactions (sender_user_id, receiver_user_id, amount, currency, status, description, created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, datetime('now', '-1 days'), datetime('now', '-1 days'))", (lakshmi_id, mom_id, 500.0, 'INR', 'SUCCESS', 'Grocery reimbursement'))
            ]
            
            # Combine all seed operations
            self.execute_transaction(acc_queries + payee_queries + device_queries + passkey_queries + totp_queries + tx_queries)
            logger.info("Database seeding completed successfully.")
            
        except Exception as e:
            logger.error(f"Error seeding database: {e}")
            raise e

db = DatabaseManager()
