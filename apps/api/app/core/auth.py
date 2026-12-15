"""Supabase JWT verification. Every protected route depends on `current_user`."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import get_settings

_bearer = HTTPBearer(auto_error=False)
_jwks_client: PyJWKClient | None = None


def _jwks() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = PyJWKClient(get_settings().jwks_url, cache_keys=True, lifespan=3600)
    return _jwks_client


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    email: str | None


def decode_token(token: str) -> dict:
    settings = get_settings()
    header = jwt.get_unverified_header(token)
    alg = header.get("alg")
    options = {"require": ["exp", "sub"]}
    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("HS256 token but SUPABASE_JWT_SECRET is not configured")
        key: object = settings.supabase_jwt_secret
    else:
        key = _jwks().get_signing_key_from_jwt(token).key
    return jwt.decode(
        token,
        key,  # type: ignore[arg-type]
        algorithms=[alg] if alg in ("HS256", "RS256", "ES256") else [],
        audience="authenticated",
        issuer=settings.jwt_issuer,
        options=options,  # type: ignore[arg-type]
    )


async def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    try:
        claims = decode_token(creds.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Invalid token: {exc}") from exc
    return CurrentUser(id=UUID(claims["sub"]), email=claims.get("email"))


UserDep = Annotated[CurrentUser, Depends(current_user)]
