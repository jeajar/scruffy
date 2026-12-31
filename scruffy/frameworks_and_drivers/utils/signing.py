"""Signatures that prove Scruffy issued a value."""

import hashlib
import hmac

from scruffy.frameworks_and_drivers.config.settings import settings


def sign_data(data: str) -> str:
    """Sign data with HMAC-SHA256."""
    key = settings.api_secret_key.encode()
    return hmac.new(key, data.encode(), hashlib.sha256).hexdigest()


def verify_signature(data: str, signature: str) -> bool:
    """Verify HMAC signature."""
    return hmac.compare_digest(sign_data(data).encode(), signature.encode())


def digest_token(user_id: int) -> str:
    """Lets whoever holds it change this user's digest subscription, only that."""
    return f"{user_id}.{sign_data(f'digest:{user_id}')}"


def verify_digest_token(token: str) -> int | None:
    """The user a digest token was issued for, or None if it is not genuine."""
    user_id, _, signature = token.partition(".")
    if not verify_signature(f"digest:{user_id}", signature):
        return None
    return int(user_id)
