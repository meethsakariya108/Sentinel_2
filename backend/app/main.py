import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import config
from app.database.connection import db
from app.routers import users, payments, security, auth, demo

# Set up logging format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger("sentinel_pay")

app = FastAPI(
    title="Sentinel Pay - Adaptive Authentication Engine API",
    description="Hackathon prototype implementing adaptive, threat-aware risk engine logic.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Set up CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers under prefix '/api'
app.include_router(users.router, prefix="/api")
app.include_router(payments.router, prefix="/api")
app.include_router(security.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(demo.router, prefix="/api")

@app.on_event("startup")
async def startup_event():
    """Initializes the SQLite or SQL Server database tables and seeds them if empty."""
    try:
        db.initialize_database()
        logger.info("Application startup and database initialization completed successfully.")
    except Exception as e:
        logger.critical(f"Database initialization failed: {e}", exc_info=True)

@app.get("/api/health")
def health_check():
    """Simple API health assessment."""
    return {
        "status": "healthy",
        "database": "SQLite" if db.is_sqlite else "SQL Server",
        "demo_mode": config.DEMO_MODE,
        "webauthn": config.WEBAUTHN_ENABLED
    }
