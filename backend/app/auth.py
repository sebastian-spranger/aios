import hmac
import hashlib
import base64
import json
import time
from typing import Optional, Dict, Any
import jwt
from fastapi import Header, HTTPException, status
from app.config import settings

def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')

def _base64url_decode(s: str) -> bytes:
    padding = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)

def create_founder_session_token(email: Optional[str] = None, role: str = "founder", days_valid: int = 30) -> str:
    """Generates an HMAC-SHA256 signed session token for the founder."""
    if not settings.AUTH_SECRET_KEY:
        raise RuntimeError("AUTH_SECRET_KEY must be configured before creating a session")
    target_email = email or (settings.ALLOWED_FOUNDER_EMAILS[0] if settings.ALLOWED_FOUNDER_EMAILS else "local@aios.example")
    payload = {
        "email": target_email.lower(),
        "role": role,
        "iat": int(time.time()),
        "exp": int(time.time()) + (days_valid * 86400)
    }
    header = {"alg": "HS256", "typ": "AIOS-JWT"}
    
    header_b64 = _base64url_encode(json.dumps(header).encode('utf-8'))
    payload_b64 = _base64url_encode(json.dumps(payload).encode('utf-8'))
    
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(settings.AUTH_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _base64url_encode(signature)
    
    return f"{header_b64}.{payload_b64}.{sig_b64}"

def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """Verifies an AIOS HMAC token and checks the configured email allowlist."""
    if not token:
        return None
        
    parts = token.split('.')
    if len(parts) != 3:
        return None
        
    header_b64, payload_b64, sig_b64 = parts
    
    try:
        header_data = json.loads(_base64url_decode(header_b64).decode('utf-8'))
        if header_data.get("typ") != "AIOS-JWT" or header_data.get("alg") != "HS256":
            return None
        signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
        expected_sig = hmac.new(settings.AUTH_SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
        actual_sig = _base64url_decode(sig_b64)
        
        if hmac.compare_digest(expected_sig, actual_sig):
            payload_data = json.loads(_base64url_decode(payload_b64).decode('utf-8'))
            if payload_data.get("exp", 0) > time.time():
                # Verify whitelisted email
                email = payload_data.get("email", "").lower()
                if email in [e.lower() for e in settings.ALLOWED_FOUNDER_EMAILS]:
                    return payload_data
    except Exception:
        pass

    return None


def verify_clerk_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate a Clerk JWT using an explicitly configured public key."""
    if not token or not settings.CLERK_JWT_KEY or not settings.CLERK_JWT_ISSUER:
        return None

    try:
        options = {"require": ["exp", "sub", "iss"]}
        decode_kwargs = {
            "key": settings.CLERK_JWT_KEY,
            "algorithms": ["RS256", "ES256"],
            "issuer": settings.CLERK_JWT_ISSUER,
            "options": options,
        }
        if settings.CLERK_JWT_AUDIENCE:
            decode_kwargs["audience"] = settings.CLERK_JWT_AUDIENCE
        claims = jwt.decode(token, **decode_kwargs)
        claims["email"] = str(
            claims.get("email")
            or claims.get("email_address")
            or claims.get("primary_email_address")
            or ""
        ).lower()
        return claims
    except jwt.InvalidTokenError:
        return None

async def get_current_founder(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Dependency ensuring incoming request is authenticated as the whitelisted founder."""
    if not settings.ENABLE_AUTH:
        default_email = settings.ALLOWED_FOUNDER_EMAILS[0] if settings.ALLOWED_FOUNDER_EMAILS else "local@aios.example"
        return {"email": default_email, "role": "founder", "auth_enabled": False}
        
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide Authorization: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization format. Expected Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    user = verify_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Invalid token or account not whitelisted.",
        )
        
    return user
