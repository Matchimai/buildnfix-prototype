import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'buildnfix.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max upload

    # AI configuration - works via OpenRouter (https://openrouter.ai) so the
    # same code can call many model providers with one API key.
    # If no key is set, the app falls back to a rule-based draft generator
    # so the demo still works offline / without billing set up.
    OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
    AI_MODEL = os.environ.get("AI_MODEL", "anthropic/claude-3-haiku")

    VAT_RATE = 0.05  # 5% UAE VAT

    # Used to build wa.me deep links (no country code prefix "+")
    COMPANY_WHATSAPP_DEFAULT = os.environ.get("COMPANY_WHATSAPP_DEFAULT", "971500000000")
