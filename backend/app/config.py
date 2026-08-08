import os
from pathlib import Path
from dotenv import load_dotenv

# Load env variables from .env if it exists
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

class Config:
    # Database
    DB_SERVER = os.getenv("DB_SERVER", "").strip()
    DB_PORT = os.getenv("DB_PORT", "1433").strip()
    DB_NAME = os.getenv("DB_NAME", "SentinelPay").strip()
    DB_USER = os.getenv("DB_USER", "").strip()
    DB_PASSWORD = os.getenv("DB_PASSWORD", "").strip()
    DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server").strip()
    
    # CORS
    cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:4200").strip()
    CORS_ORIGINS = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]
    
    # WebAuthn
    WEBAUTHN_ENABLED = os.getenv("WEBAUTHN_ENABLED", "true").lower() == "true"
    WEBAUTHN_RP_NAME = os.getenv("WEBAUTHN_RP_NAME", "Sentinel Pay").strip()
    WEBAUTHN_RP_ID = os.getenv("WEBAUTHN_RP_ID", "localhost").strip()
    WEBAUTHN_ORIGIN = os.getenv("WEBAUTHN_ORIGIN", "http://localhost:4200").strip()
    
    # Demo Mode
    DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"

    # Derived Paths
    BASE_DIR = Path(__file__).resolve().parent.parent
    SQLITE_DB_PATH = BASE_DIR / "sentinel_pay.db"

config = Config()
