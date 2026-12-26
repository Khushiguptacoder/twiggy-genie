
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta, timezone
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


def _log_jwt_environment_diagnostic():
    logger.warning(
        "JWT startup diagnostic: JWT_SECRET_KEY exists=%s non_empty=%s "
        "JWT_SECRET_KEY_TEST exists=%s non_empty=%s APP_ENV=%r",
        "JWT_SECRET_KEY" in os.environ,
        bool(os.environ.get("JWT_SECRET_KEY")),
        "JWT_SECRET_KEY_TEST" in os.environ,
        bool(os.environ.get("JWT_SECRET_KEY_TEST")),
        os.environ.get("APP_ENV", "<unset>"),
    )


SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    _log_jwt_environment_diagnostic()
    raise RuntimeError("JWT_SECRET_KEY environment variable is required")

ALGORITHM = "HS256"


def hash_password(password: str):
    return pwd_context.hash(password)


def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict):
    payload = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(hours=24)

    payload.update({"exp": expire})

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)