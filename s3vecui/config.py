import os
import secrets

SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
DB_PATH = os.environ.get("DB_PATH", "s3vecui.db")
ALLOW_SIGNUP = os.environ.get("ALLOW_SIGNUP", "1") not in ("0", "false", "no")
DEFAULT_REGION = os.environ.get("DEFAULT_REGION", "us-east-1")
SESSION_MAX_AGE = int(os.environ.get("SESSION_MAX_AGE", 24 * 3600))
