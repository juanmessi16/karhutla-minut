"""Konfigurasi aplikasi Karhutla Minahasa Utara."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:  # python-dotenv opsional
    pass

BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB
    UPLOAD_DIR = BASE_DIR / "static" / "uploads"
    DB_PATH = BASE_DIR / "data" / "karhutla.db"
    DATASET_RAW = BASE_DIR / "data" / "dataset_karhutla.csv"
    DATASET_CLEAN = BASE_DIR / "data" / "dataset_bersih.csv"
    LOG_DIR = BASE_DIR / "logs"
    ALLOWED_EXT = {"jpg", "jpeg", "png", "webp"}

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    FORCE_OFFLINE_MODE = os.getenv("FORCE_OFFLINE_MODE", "0") == "1"

    WHATSAPP_WEBHOOK_URL = os.getenv("WHATSAPP_WEBHOOK_URL", "")
    WHATSAPP_TARGET = os.getenv("WHATSAPP_TARGET", "")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

    # Ambang keputusan
    MIN_CONFIDENCE = 0.55           # di bawah ini -> tinjau manual
    DUPLICATE_RADIUS_M = 500        # laporan ganda / korobrasi
    DUPLICATE_WINDOW_MIN = 30
    EXIF_MISMATCH_M = 2000          # selisih GPS EXIF vs GPS laporan yang dicurigai
    MAX_REPORT_AGE_MIN = 24 * 60    # laporan dari klien tidak boleh terlalu lama/ masa depan
