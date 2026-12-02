from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from jwt import PyJWKClient, PyJWKClientError


class OrgRole(StrEnum):
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Verified identity extracted from a validated Supabase JWT."""

    user_id: UUID
    email: str | None
    claims: dict[str, Any]


@dataclass(frozen=True, slots=True)
class CurrentContext:
    """Authoritative user + organization membership context resolved from the database."""

    user_id: UUID
    email: str
    full_name: str | None
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: OrgRole


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=5)


def verify_supabase_jwt(token: str, settings: Settings | None = None) -> AuthenticatedPrincipal:
    """
    Independently verify a Supabase access token (signature, exp, iss, aud).

    Algorithm selection is strictly constrained by server configuration
    (SUPABASE_JWT_ALLOWED_ALGORITHMS). Asymmetric JWKS verification (ES256/RS256)
    is preferred; HS256 is permitted only when explicitly allowlisted AND
    SUPABASE_JWT_SECRET is configured.
    """
    cfg = settings or get_settings()
    if not token:
        raise AuthenticationError("Missing bearer token")

    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Malformed access token") from exc

    alg = header.get("alg")
    if not isinstance(alg, str) or alg not in cfg.SUPABASE_JWT_ALLOWED_ALGORITHMS:
        raise AuthenticationError("Unsupported or disallowed token signing algorithm")

    options = {
        "require": ["sub", "exp", "aud", "iss"],
        "verify_signature": True,
        "verify_exp": True,
        "verify_aud": True,
        "verify_iss": True,
    }

    try:
        if alg in ("RS256", "ES256"):
            jwk_client = _get_jwk_client(cfg.jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=[
                    a for a in cfg.SUPABASE_JWT_ALLOWED_ALGORITHMS if a in ("RS256", "ES256")
                ],
                audience=cfg.SUPABASE_JWT_AUDIENCE,
                issuer=cfg.jwt_issuer,
                options=options,
            )
        elif alg == "HS256":
            if not cfg.SUPABASE_JWT_SECRET or len(cfg.SUPABASE_JWT_SECRET) < 32:
                raise AuthenticationError("HS256 token verification is not properly configured")
            payload = jwt.decode(
                token,
                cfg.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience=cfg.SUPABASE_JWT_AUDIENCE,
                issuer=cfg.jwt_issuer,
                options=options,
            )
        else:
            raise AuthenticationError("Unsupported or disallowed token signing algorithm")
    except PyJWKClientError as exc:
        raise AuthenticationError("Unable to verify token signing key") from exc
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session has expired") from exc
    except jwt.InvalidAudienceError as exc:
        raise AuthenticationError("Invalid token audience") from exc
    except jwt.InvalidIssuerError as exc:
        raise AuthenticationError("Invalid token issuer") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid access token") from exc

    try:
        user_id = UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid subject claim in token") from exc

    return AuthenticatedPrincipal(
        user_id=user_id,
        email=payload.get("email"),
        claims=payload,
    )


CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """Prevent spreadsheet formula injection in exported untrusted text fields."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text
