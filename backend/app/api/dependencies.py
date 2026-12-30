from __future__ import annotations

import hmac
from dataclasses import dataclass

from fastapi import Depends, Header

from app.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Backend-enforced user identity and authorization context."""

    user_id: str
    is_authenticated: bool


def _extract_token(authorization: str | None, x_api_key: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()
    return None


def get_auth_context(
    settings: Settings = Depends(get_settings),
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> AuthContext:
    """Resolve user identity and validate API token when configured."""
    user_id = (x_user_id or "default").strip()[:100] or "default"
    expected_token = settings.api_auth_token.get_secret_value().strip()
    provided_token = _extract_token(authorization, x_api_key)

    if not expected_token:
        # Local dev mode without API_AUTH_TOKEN configured: isolate by X-User-ID only.
        return AuthContext(user_id=user_id, is_authenticated=True)

    is_valid = bool(provided_token) and hmac.compare_digest(provided_token, expected_token)
    return AuthContext(user_id=user_id, is_authenticated=is_valid)


def require_modify_authorization(
    auth: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    """Enforce backend authorization for modifying or deleting protected records."""
    if not auth.is_authenticated:
        raise UnauthorizedError(
            "Valid Authorization Bearer token or X-API-Key header is required to modify or delete tasks."
        )
    return auth
