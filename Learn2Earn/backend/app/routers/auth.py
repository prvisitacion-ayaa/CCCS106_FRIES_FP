
"""Authentication endpoints for Learn2Earn."""

import secrets
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.passwords import hash_password, verify_password
from app.core.security import create_access_token, decode_access_token
from app.dependencies import get_current_user, get_db
from app.models.password_reset import PasswordReset
from app.models.pending_registration import PendingRegistration
from app.models.user import User
from app.models.revoked_token import RevokedToken
from app.schemas import (
    LoginRequest,
    RegistrationRequest,
    RegistrationVerificationRequest,
    TokenResponse,
    UserResponse,
    PasswordResetRequest,
    ResetCodeVerificationRequest,
    StudentEmailRequest,
)
from app.services.mailer import mailer

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)

OTP_MINUTES = 10
RESEND_SECONDS = 60


@router.post("/register", status_code=status.HTTP_202_ACCEPTED)
def register(
    details: RegistrationRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Start student registration and send an email verification code."""

    email = str(details.email).strip().lower()

    existing_user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered.",
        )

    now = time.time()

    pending = db.scalar(
        select(PendingRegistration).where(
            func.lower(PendingRegistration.email) == email
        )
    )

    if pending and now - pending.created_ts < RESEND_SECONDS:
        wait = int(RESEND_SECONDS - (now - pending.created_ts)) + 1
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {wait} seconds before requesting another code.",
        )

    if not mailer.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service is not configured.",
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash, code_salt = hash_password(code)
    password_hash, password_salt = hash_password(details.password)

    if pending is not None:
        db.delete(pending)

    pending = PendingRegistration(
        email=email,
        full_name=details.full_name.strip(),
        password_hash=password_hash,
        salt=password_salt,
        course=details.course.strip(),
        year_level=details.year_level.strip(),
        code_hash=code_hash,
        code_salt=code_salt,
        created_ts=now,
        expires_ts=now + OTP_MINUTES * 60,
        attempts=0,
    )

    db.add(pending)
    db.commit()

    if not mailer.send_verification_otp(email, code, OTP_MINUTES):
        db.delete(pending)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send the verification email. Please try again.",
        )

    return {
        "message": "Verification code sent. It expires in 10 minutes."
    }


@router.post("/verify-registration", response_model=TokenResponse)
def verify_registration(
    details: RegistrationVerificationRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify the student's email and create their account."""

    email = str(details.email).strip().lower()

    pending = db.scalar(
        select(PendingRegistration).where(
            func.lower(PendingRegistration.email) == email
        )
    )

    if pending is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending registration found. Please register again.",
        )

    if time.time() > pending.expires_ts:
        db.delete(pending)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code expired. Please register again.",
        )

    if pending.attempts >= 5:
        db.delete(pending)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many incorrect attempts. Please register again.",
        )

    if not verify_password(
        details.code,
        pending.code_hash,
        pending.code_salt,
    ):
        pending.attempts += 1

        if pending.attempts >= 5:
            db.delete(pending)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Too many incorrect attempts. Please register again.",
            )

        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect verification code.",
        )

    existing_user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if existing_user is not None:
        db.delete(pending)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered.",
        )

    user = User(
        full_name=pending.full_name,
        email=email,
        password_hash=pending.password_hash,
        salt=pending.salt,
        course=pending.course,
        year_level=pending.year_level,
        role="student",
        is_active=True,
        email_verified=True,
    )

    db.add(user)
    db.delete(pending)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already registered.",
        )

    access_token = create_access_token(user.id, user.role)

    return TokenResponse(
        access_token=access_token,
        user=user,
    )


@router.post("/forgot-password")
def forgot_password(
    details: StudentEmailRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Send a recovery code to an eligible student account."""

    email = str(details.email).strip().lower()

    user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    generic_message = (
        "If this is an eligible account, a recovery code was sent. "
        "It expires in 10 minutes."
    )

    if (
        user is None
        or not user.is_active
        or user.role != "student"
    ):
        return {"message": generic_message}

    stage = "reset" if user.email_verified else "verification"

    if not mailer.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service is not configured.",
        )

    now = time.time()

    existing_code = db.scalar(
        select(PasswordReset).where(
            PasswordReset.user_id == user.id
        )
    )

    if existing_code and now - existing_code.created_ts < RESEND_SECONDS:
        wait = int(RESEND_SECONDS - (now - existing_code.created_ts)) + 1
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {wait} seconds before requesting another code.",
        )

    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash, code_salt = hash_password(code)

    if existing_code is not None:
        db.delete(existing_code)

    reset_code = PasswordReset(
        user_id=user.id,
        code_hash=code_hash,
        salt=code_salt,
        created_ts=now,
        expires_ts=now + OTP_MINUTES * 60,
        attempts=0,
    )

    db.add(reset_code)
    db.commit()

    if user.email_verified:
        sent = mailer.send_otp(email, code, OTP_MINUTES)
    else:
        sent = mailer.send_verification_otp(email, code, OTP_MINUTES)

    if not sent:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send the recovery email. Please try again.",
        )

    return {
        "message": generic_message,
        "stage": stage,
    }



@router.post("/verify-existing-email")
def verify_existing_email(
    details: ResetCodeVerificationRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Verify an existing student's email address."""

    email = str(details.email).strip().lower()

    user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if (
        user is None
        or not user.is_active
        or user.role != "student"
        or user.email_verified
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    reset_code = db.scalar(
        select(PasswordReset).where(
            PasswordReset.user_id == user.id
        )
    )

    if reset_code is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if time.time() > reset_code.expires_ts:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code expired. Please request another.",
        )

    if reset_code.attempts >= 5:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many incorrect attempts. Please request another code.",
        )

    if not verify_password(
        details.code,
        reset_code.code_hash,
        reset_code.salt,
    ):
        reset_code.attempts += 1

        if reset_code.attempts >= 5:
            db.delete(reset_code)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Too many incorrect attempts. Please request another code.",
            )

        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect verification code.",
        )

    user.email_verified = True
    db.delete(reset_code)
    db.commit()

    return {"message": "Email successfully verified."}


@router.post("/verify-reset-code")
def verify_reset_code(
    details: ResetCodeVerificationRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Verify a password-reset code without changing the password."""

    email = str(details.email).strip().lower()

    user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if (
        user is None
        or not user.is_active
        or user.role != "student"
        or not user.email_verified
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code.",
        )

    reset_code = db.scalar(
        select(PasswordReset).where(
            PasswordReset.user_id == user.id
        )
    )

    if reset_code is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code.",
        )

    if time.time() > reset_code.expires_ts:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset code expired. Please request another.",
        )

    if reset_code.attempts >= 5:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many incorrect attempts. Please request another code.",
        )

    if not verify_password(
        details.code,
        reset_code.code_hash,
        reset_code.salt,
    ):
        reset_code.attempts += 1

        if reset_code.attempts >= 5:
            db.delete(reset_code)

        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect reset code.",
        )

    return {"message": "Reset code verified successfully."}



@router.post("/reset-password")
def reset_password(
    details: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Change a student's password after verifying the reset code."""

    email = str(details.email).strip().lower()

    user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if (
        user is None
        or not user.is_active
        or user.role != "student"
        or not user.email_verified
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code.",
        )

    reset_code = db.scalar(
        select(PasswordReset).where(
            PasswordReset.user_id == user.id
        )
    )

    if reset_code is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code.",
        )

    if time.time() > reset_code.expires_ts:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset code expired. Please request another.",
        )

    if reset_code.attempts >= 5:
        db.delete(reset_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many incorrect attempts. Please request another code.",
        )

    if not verify_password(
        details.code,
        reset_code.code_hash,
        reset_code.salt,
    ):
        reset_code.attempts += 1

        if reset_code.attempts >= 5:
            db.delete(reset_code)

        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect reset code.",
        )

    password_hash, password_salt = hash_password(details.new_password)
    user.password_hash = password_hash
    user.salt = password_salt

    db.delete(reset_code)
    db.commit()

    return {"message": "Password successfully reset."}


@router.post("/login", response_model=TokenResponse)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate a user and return an access token."""

    statement = select(User).where(
        func.lower(User.email) == str(credentials.email).lower()
    )
    user = db.scalar(statement)

    if (
        user is None
        or not verify_password(
            credentials.password,
            user.password_hash,
            user.salt,
        )
        or not user.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    access_token = create_access_token(user.id, user.role)

    return TokenResponse(
        access_token=access_token,
        user=user,
    )


@router.get("/me", response_model=UserResponse)
def get_my_account(
    current_user: User = Depends(get_current_user),
) -> User:
    """Return the authenticated user's account information."""
    return current_user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Revoke the current bearer token until its original expiry."""
    if credentials is None:
        return
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        return
    expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
    token_id = payload["jti"]
    existing = db.get(RevokedToken, token_id)
    if existing is None:
        db.add(RevokedToken(token_id=token_id, expires_at=expires_at))
        db.commit()
