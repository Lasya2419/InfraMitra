import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if present
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

class Config:
    # Flask Environment & Debug
    FLASK_ENV = os.getenv("FLASK_ENV", "production")
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")

    # Cryptographic Secret Key (falls back to an ephemeral key if SECRET_KEY is unset)
    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()

    # SQLite Database File Path (supports persistent mount volume)
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "inframitra.db"))
    
    # Asset & Data Folders
    STATIC_FOLDER = BASE_DIR / "static"
    UPLOAD_FOLDER = STATIC_FOLDER / "uploads"
    QR_FOLDER = STATIC_FOLDER / "qr_codes"
    TEST_SAMPLES_FOLDER = STATIC_FOLDER / "test_samples"
    DATASET_FOLDER = BASE_DIR / "dataset"
    
    # File upload rules
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB limit
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    
    # QR Base URL (Defaults to localhost, override with public domain/HTTPS in production)
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5000").rstrip("/")
    
    # Initial Admin Provisioning Settings (configure via .env or use create_admin.py)
    INITIAL_ADMIN_USERNAME = os.getenv("INITIAL_ADMIN_USERNAME", "admin").strip().lower()
    INITIAL_ADMIN_PASSWORD = os.getenv("INITIAL_ADMIN_PASSWORD", "")

    # AI Model Parameters
    AI_CONFIDENCE_THRESHOLD = float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.60"))
    
    # Standard Infrastructure Problem Categories
    CATEGORIES = [
        "Water leakage or dripping taps",
        "Overflowing taps or water tanks",
        "Damaged water pipes",
        "Drainage or waterlogging",
        "Damaged public facilities",
        "Other maintenance problems"
    ]
    
    # Priority Levels
    PRIORITY_LEVELS = ["Low", "Medium", "High", "Urgent"]
    
    # Maintenance Workflow Status Levels
    STATUS_LEVELS = ["Pending", "In Progress", "Resolved"]
    
    # Ensure application directories exist
    @classmethod
    def init_app(cls):
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.QR_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.TEST_SAMPLES_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.DATASET_FOLDER.mkdir(parents=True, exist_ok=True)
