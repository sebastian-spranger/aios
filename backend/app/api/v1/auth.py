import hmac
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from app.config import settings
from app.auth import create_founder_session_token, verify_clerk_token, get_current_founder

router = APIRouter(prefix="/auth", tags=["auth"])

class VerifyCodeRequest(BaseModel):
    code: str
    email: Optional[str] = None

class AuthResponse(BaseModel):
    status: str
    token: str
    email: str
    role: str

class ClerkSyncRequest(BaseModel):
    token: str

@router.get("/config")
async def get_auth_config():
    """Returns public configuration for the login screen without leaking sensitive data."""
    return {
        "auth_enabled": settings.ENABLE_AUTH,
        "clerk_enabled": bool(settings.CLERK_PUBLISHABLE_KEY),
        "clerk_publishable_key": settings.CLERK_PUBLISHABLE_KEY,
    }

@router.post("/verify-code", response_model=AuthResponse)
async def verify_invite_code(payload: VerifyCodeRequest):
    """Verifies founder master code / invite code / key and returns a 30-day signed session token."""
    input_code = payload.code.strip()
    
    valid_codes = {
        settings.FOUNDER_INVITE_CODE.strip(),
    }
    valid_codes = {c for c in valid_codes if c}
    
    # Check if input matches any valid secret passcode with constant-time comparison
    is_valid = any(
        hmac.compare_digest(input_code.encode('utf-8'), vc.encode('utf-8'))
        for vc in valid_codes
    )
    
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Ungültiger Passcode oder Secret Key."
        )
        
    target_email = payload.email.strip().lower() if payload.email else (settings.ALLOWED_FOUNDER_EMAILS[0] if settings.ALLOWED_FOUNDER_EMAILS else "local@aios.example")
    allowed_emails = [email.strip().lower() for email in settings.ALLOWED_FOUNDER_EMAILS]
    if allowed_emails and target_email not in allowed_emails:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The requested email is not in the configured allowlist.",
        )
    token = create_founder_session_token(email=target_email, role="founder", days_valid=30)
    
    return AuthResponse(
        status="success",
        token=token,
        email=target_email,
        role="founder"
    )

@router.post("/clerk-sync", response_model=AuthResponse)
async def sync_clerk_auth(payload: ClerkSyncRequest):
    """Validates that a Clerk-authenticated user is authorized to access AIOS."""
    clerk_claims = verify_clerk_token(payload.token)
    if not clerk_claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid Clerk JWT is required.",
        )

    user_email = str(clerk_claims.get("email", "")).strip().lower()
    if not user_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The verified Clerk token does not contain an email claim.",
        )
    allowed_emails = [e.strip().lower() for e in settings.ALLOWED_FOUNDER_EMAILS]
    
    # Check whitelist (or if email belongs to founder)
    is_allowed = bool(allowed_emails) and user_email in allowed_emails
    
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Zugriff verweigert: Account '{user_email}' ist nicht autorisiert."
        )
        
    # Generate a local session only after the upstream JWT was verified.
    token = create_founder_session_token(email=user_email, role="founder", days_valid=30)
    
    return AuthResponse(
        status="success",
        token=token,
        email=user_email,
        role="founder"
    )


@router.get("/session")
async def verify_session(user: dict = Depends(get_current_founder)):
    """Verifies if the current Bearer token is valid and active."""
    return {
        "status": "valid",
        "user": user
    }
