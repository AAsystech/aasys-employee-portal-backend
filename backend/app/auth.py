from functools import lru_cache
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt import PyJWKClient, decode, InvalidTokenError
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import AppUser

bearer = HTTPBearer(auto_error=True)

@lru_cache
def jwks_client() -> PyJWKClient:
    return PyJWKClient(f"{settings.neon_auth_url.rstrip('/')}/.well-known/jwks.json")

def _claim(payload: dict, *names: str):
    for name in names:
        value = payload.get(name)
        if value:
            return value
    return None

def verify_token(token: str) -> dict:
    try:
        key = jwks_client().get_signing_key_from_jwt(token).key
        options = {"verify_aud": bool(settings.neon_auth_audience)}
        kwargs = {"algorithms": ["RS256", "EdDSA"], "options": options}
        if settings.neon_auth_issuer:
            kwargs["issuer"] = settings.neon_auth_issuer
        if settings.neon_auth_audience:
            kwargs["audience"] = settings.neon_auth_audience
            print("VERIFY KWARGS:", kwargs)
            print("TOKEN:", token[:50])
        return decode(token, key=key, **kwargs)
    except InvalidTokenError as exc:
        print("AUTH ERROR:", repr(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid auth token: {type(exc).__name__}: {str(exc)}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unable to verify auth token: {type(exc).__name__}: {str(exc)}",
        ) from exc
def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> AppUser:
    payload = verify_token(creds.credentials)
    email = (_claim(payload, "email", "user_email") or "").lower()
    neon_user_id = str(_claim(payload, "sub", "user_id", "id") or "")
    name = _claim(payload, "name", "display_name")
    if not email or not neon_user_id:
        raise HTTPException(status_code=401, detail="Token missing required user claims")
    if not email.endswith("@" + settings.allowed_email_domain.lower()):
        raise HTTPException(status_code=403, detail="Only company email accounts are allowed")
    user = db.query(AppUser).filter(AppUser.neon_user_id == neon_user_id).first()
    is_admin = email == settings.admin_email.lower()
    if not user:
        user = AppUser(neon_user_id=neon_user_id, email=email, name=name, is_admin=is_admin)
        db.add(user)
    else:
        user.email = email
        user.name = name or user.name
        user.is_admin = is_admin
    db.commit()
    db.refresh(user)
    return user

def require_admin(user: AppUser = Depends(get_current_user)) -> AppUser:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
