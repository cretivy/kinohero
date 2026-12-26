import hashlib
import hmac
import json
from dataclasses import dataclass
from urllib.parse import parse_qsl

from fastapi import Header, HTTPException, status

from app.config import settings


@dataclass
class TelegramWebAppUser:
    id: int
    first_name: str
    username: str | None = None


def verify_telegram_init_data(init_data: str, bot_token: str) -> TelegramWebAppUser:
    """Validate Telegram WebApp initData signature using HMAC-SHA256."""
    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash in initData")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Invalid initData signature")

    user_raw = parsed.get("user")
    if not user_raw:
        raise ValueError("Missing user in initData")

    user_data = json.loads(user_raw)
    return TelegramWebAppUser(
        id=int(user_data["id"]),
        first_name=user_data.get("first_name", "Do‘st"),
        username=user_data.get("username"),
    )


async def get_current_tg_user(
    x_telegram_init_data: str | None = Header(default=None),
    x_dev_user_id: int | None = Header(default=None),
    x_dev_user_name: str | None = Header(default=None),
) -> TelegramWebAppUser:
    """Extract authenticated Telegram user from Mini App headers."""
    if x_telegram_init_data and settings.bot_token:
        try:
            return verify_telegram_init_data(x_telegram_init_data, settings.bot_token)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Telegram autentifikatsiyasi xatosi: {exc}",
            ) from exc

    if settings.dev_mode and x_dev_user_id:
        return TelegramWebAppUser(
            id=x_dev_user_id,
            first_name=x_dev_user_name or f"TestUser_{x_dev_user_id}",
            username=f"dev_{x_dev_user_id}",
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Ilovani Telegram orqali oching (initData topilmadi).",
    )
