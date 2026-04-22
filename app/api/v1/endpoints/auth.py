# """
# Authentication & Authorization endpoints.
# """
# from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
# from sqlalchemy.ext.asyncio import AsyncSession
# from sqlalchemy import select, update
# from datetime import datetime, timedelta, timezone
# import secrets

# from app.db.database import get_db
# from app.models.models import User, Session, AuditLog
# from app.schemas.schemas import (
#     SimpleMessageResponse, UserRegisterRequest, LoginRequest, OTPVerifyRequest,
#     PasswordResetRequest, PasswordResetConfirm, TokenResponse,
#     RefreshTokenRequest, MessageResponse, TOTPVerifyRequest
# )
# from app.core.security import (
#     verify_password, get_password_hash, create_access_token,
#     create_refresh_token, decode_token, generate_otp,
#     generate_totp_secret, verify_totp, get_totp_uri
# )
# from app.core.config import settings
# from app.services.email_service import send_verification_email, send_password_reset_email
# from app.services.redis_service import cache_otp, verify_cached_otp

# router = APIRouter(prefix="/auth", tags=["Authentication"])


# import uuid
# from datetime import datetime, timezone

# @router.post("/register", response_model=MessageResponse, status_code=201)
# async def register(
#     payload: UserRegisterRequest,
#     background_tasks: BackgroundTasks,
#     db: AsyncSession = Depends(get_db),
# ):
#     existing = await db.execute(select(User).where(User.email == payload.email))
#     if existing.scalar_one_or_none():
#         raise HTTPException(status_code=409, detail="Email already registered")

#     user = User(
#         name=payload.name,
#         email=payload.email,
#         phone=payload.phone,
#         password_hash=get_password_hash(payload.password),
#         role="user",
#         user_type="user",
#         is_verified=False,
#         password_changed_at=datetime.now(timezone.utc),
#     )

#     db.add(user)
#     await db.commit()
#     await db.refresh(user)

#     otp = generate_otp()
#     await cache_otp(payload.email, otp, settings.OTP_EXPIRE_MINUTES * 60)

#     background_tasks.add_task(send_verification_email, payload.email, payload.name, otp)

#     db.add(AuditLog(
#         user_id=user.user_id,
#         action_type="USER_REGISTER",
#         entity_type="USER",
#         entity_id=str(user.user_id),
#     ))

#     await db.commit()

#     # ✅ Proper response
#     return MessageResponse(
#         message_id=str(uuid.uuid4()),
#         conversation_id=str(uuid.uuid4()),
#         sender="system",
#         message_text="Registration successful. Please verify your email with the OTP sent.",
#         timestamp=datetime.now(timezone.utc),
#         intent="user_registration",
#         entities={
#             "email": payload.email,
#             "user_id": user.user_id
#         }
#     )

# @router.post("/verify-email", response_model=SimpleMessageResponse)
# async def verify_email(payload: OTPVerifyRequest, db: AsyncSession = Depends(get_db)):
#     valid = await verify_cached_otp(payload.email, payload.otp)
#     if not valid:
#         raise HTTPException(status_code=400, detail="Invalid or expired OTP")

#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")

#     user.is_verified = True
#     db.add(AuditLog(user_id=user.user_id, action_type="EMAIL_VERIFIED", entity_type="USER", entity_id=str(user.user_id)))
#     return SimpleMessageResponse(message="Email verified successfully")

# @router.post("/login", response_model=TokenResponse)
# async def login(
#     payload: LoginRequest,
#     request: Request,
#     db: AsyncSession = Depends(get_db),
# ):
#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()

#     if not user:
#         raise HTTPException(status_code=401, detail="Invalid credentials")

#     # Check lockout
#     if user.locked_until and user.locked_until > datetime.now(timezone.utc):
#         raise HTTPException(
#             status_code=423,
#             detail=f"Account locked. Try again after {user.locked_until.isoformat()}"
#         )

#     if not verify_password(payload.password, user.password_hash):
#         user.failed_attempts += 1
#         if user.failed_attempts >= settings.MAX_LOGIN_ATTEMPTS:
#             user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=settings.LOCKOUT_DURATION_MINUTES)
#             user.failed_attempts = 0
#             db.add(AuditLog(user_id=user.user_id, action_type="ACCOUNT_LOCKED", entity_type="USER", entity_id=str(user.user_id), ip_address=request.client.host))
#         await db.commit()
#         raise HTTPException(status_code=401, detail="Invalid credentials")

#     if not user.is_verified:
#         raise HTTPException(status_code=403, detail="Email not verified")

#     # Reset failed attempts
#     user.failed_attempts = 0
#     user.locked_until = None
#     user.last_login = datetime.now(timezone.utc)

#     # If 2FA enabled, return partial token
#     if user.two_fa_enabled:
#         temp_token = create_access_token({"sub": user.user_id, "pending_2fa": True}, role=user.user_type)
#         return TokenResponse(
#             access_token=temp_token,
#             refresh_token="",
#             user_id=user.user_id,
#             role=user.role,
#             requires_2fa=True,
#         )

#     access_token = create_access_token({"sub": str(user.user_id)}, role=user.user_type)
#     refresh_token = create_refresh_token({"sub": user.user_id})

#     # Create session
#     expiry = datetime.now(timezone.utc) + timedelta(
#         minutes=settings.ADMIN_SESSION_EXPIRE_MINUTES if user.user_type == "admin" else settings.ACCESS_TOKEN_EXPIRE_MINUTES
#     )
#     session = Session(
#         user_id=user.user_id,
#         token=access_token,
#         expiry_time=expiry,
#         device_info=request.headers.get("user-agent", "")[:255],
#         ip_address=request.client.host,
#     )
#     db.add(session)
#     db.add(AuditLog(user_id=user.user_id, action_type="LOGIN", entity_type="USER", entity_id=str(user.user_id), ip_address=request.client.host))

#     return TokenResponse(
#         access_token=access_token,
#         refresh_token=refresh_token,
#         user_id=user.user_id,
#         role=user.role,
#     )


# @router.post("/verify-2fa", response_model=TokenResponse)
# async def verify_2fa(
#     payload: TOTPVerifyRequest,
#     request: Request,
#     db: AsyncSession = Depends(get_db),
# ):
#     from app.core.dependencies import bearer_scheme
#     # In a real flow the partial token would be passed; simplified here
#     raise HTTPException(status_code=501, detail="2FA verification requires partial token in Authorization header")


# @router.post("/logout", response_model=MessageResponse)
# async def logout(
#     request: Request,
#     db: AsyncSession = Depends(get_db),
# ):
#     auth = request.headers.get("Authorization", "")
#     token = auth.replace("Bearer ", "")
#     result = await db.execute(select(Session).where(Session.token == token))
#     session = result.scalar_one_or_none()
#     if session:
#         session.is_active = False
#     return MessageResponse(message="Logged out successfully")


# @router.post("/forgot-password", response_model=MessageResponse)
# async def forgot_password(
#     payload: PasswordResetRequest,
#     background_tasks: BackgroundTasks,
#     db: AsyncSession = Depends(get_db),
# ):
#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     # Always return 200 to prevent user enumeration
#     if user:
#         otp = generate_otp()
#         await cache_otp(f"reset:{payload.email}", otp, settings.OTP_EXPIRE_MINUTES * 60)
#         background_tasks.add_task(send_password_reset_email, payload.email, user.name, otp)
#     return MessageResponse(message="If registered, a password reset OTP has been sent")


# @router.post("/reset-password", response_model=MessageResponse)
# async def reset_password(payload: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
#     valid = await verify_cached_otp(f"reset:{payload.email}", payload.otp)
#     if not valid:
#         raise HTTPException(status_code=400, detail="Invalid or expired OTP")

#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")

#     user.password_hash = get_password_hash(payload.new_password)
#     user.password_changed_at = datetime.now(timezone.utc)
#     user.failed_attempts = 0
#     user.locked_until = None

#     db.add(AuditLog(user_id=user.user_id, action_type="PASSWORD_RESET", entity_type="USER", entity_id=str(user.user_id)))
#     return MessageResponse(message="Password reset successfully")


# @router.post("/refresh", response_model=TokenResponse)
# async def refresh_token(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
#     try:
#         data = decode_token(payload.refresh_token)
#         if data.get("type") != "refresh":
#             raise HTTPException(status_code=401, detail="Invalid refresh token")
#         user_id = data.get("sub")
#     except Exception:
#         raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

#     result = await db.execute(select(User).where(User.user_id == user_id))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")

#     access_token = create_access_token({"sub": user.user_id}, role=user.user_type)
#     refresh_token_new = create_refresh_token({"sub": user.user_id})

#     return TokenResponse(
#         access_token=access_token,
#         refresh_token=refresh_token_new,
#         user_id=user.user_id,
#         role=user.role,
#     )


# @router.post("/2fa/enable", response_model=dict)
# async def enable_2fa(db: AsyncSession = Depends(get_db)):
#     """Returns QR code URI for authenticator app setup."""
#     from app.core.dependencies import get_current_user
#     # Placeholder - actual implementation uses get_current_user dependency
#     return {"message": "Use the /2fa/enable endpoint with Bearer token"}


##########################
##############
####### mail trigger commented 



"""
Authentication & Authorization endpoints.
Only /register and /login are active.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timedelta, timezone

from app.db.database import get_db
from app.models.models import User, Session, AuditLog
from app.schemas.schemas import (
    UserRegisterRequest, LoginRequest, TokenResponse,
)
from app.core.security import (
    verify_password, get_password_hash,
    create_access_token, create_refresh_token,
)
from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=201)
async def register(
    payload: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password_hash=get_password_hash(payload.password),
        role="user",
        user_type="user",
        is_verified=True,
        password_changed_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()

    db.add(AuditLog(
        user_id=user.user_id,
        action_type="USER_REGISTER",
        entity_type="USER",
        entity_id=str(user.user_id),
    ))
    await db.commit()
    await db.refresh(user)

    return {
        "message": "Registration successful",
        "user_id": user.user_id,
        "email": user.email,
    }


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=423,
            detail=f"Account locked. Try again after {user.locked_until.isoformat()}"
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = datetime.now(timezone.utc) + timedelta(
                minutes=settings.LOCKOUT_DURATION_MINUTES
            )
            user.failed_attempts = 0
            db.add(AuditLog(
                user_id=user.user_id,
                action_type="ACCOUNT_LOCKED",
                entity_type="USER",
                entity_id=str(user.user_id),
                ip_address=request.client.host,
            ))
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login = datetime.now(timezone.utc)

    # Always store as string in JWT
    access_token = create_access_token({"sub": str(user.user_id)}, role=user.user_type)
    refresh_token = create_refresh_token({"sub": str(user.user_id)})

    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ADMIN_SESSION_EXPIRE_MINUTES
        if user.user_type == "admin"
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    db.add(Session(
        user_id=user.user_id,
        token=access_token,
        expiry_time=expiry,
        device_info=request.headers.get("user-agent", "")[:255],
        ip_address=request.client.host,
    ))
    db.add(AuditLog(
        user_id=user.user_id,
        action_type="LOGIN",
        entity_type="USER",
        entity_id=str(user.user_id),
        ip_address=request.client.host,
    ))
    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.user_id,
        role=user.role,
    )


# ─────────────────────────────────────────────────────────────────────────────
# COMMENTED OUT — will be re-enabled in future sprints
# ─────────────────────────────────────────────────────────────────────────────

# @router.post("/verify-email", response_model=SimpleMessageResponse)
# async def verify_email(payload: OTPVerifyRequest, db: AsyncSession = Depends(get_db)):
#     valid = await verify_cached_otp(payload.email, payload.otp)
#     if not valid:
#         raise HTTPException(status_code=400, detail="Invalid or expired OTP")
#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")
#     user.is_verified = True
#     db.add(AuditLog(user_id=user.user_id, action_type="EMAIL_VERIFIED", entity_type="USER", entity_id=str(user.user_id)))
#     return SimpleMessageResponse(message="Email verified successfully")


# @router.post("/verify-2fa", response_model=TokenResponse)
# async def verify_2fa(payload: TOTPVerifyRequest, request: Request, db: AsyncSession = Depends(get_db)):
#     raise HTTPException(status_code=501, detail="2FA verification requires partial token in Authorization header")


# @router.post("/logout")
# async def logout(request: Request, db: AsyncSession = Depends(get_db)):
#     auth = request.headers.get("Authorization", "")
#     token = auth.replace("Bearer ", "")
#     result = await db.execute(select(Session).where(Session.token == token))
#     session = result.scalar_one_or_none()
#     if session:
#         session.is_active = False
#     await db.commit()
#     return {"message": "Logged out successfully"}


# @router.post("/forgot-password")
# async def forgot_password(payload: PasswordResetRequest, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     if user:
#         otp = generate_otp()
#         await cache_otp(f"reset:{payload.email}", otp, settings.OTP_EXPIRE_MINUTES * 60)
#         background_tasks.add_task(send_password_reset_email, payload.email, user.name, otp)
#     return {"message": "If registered, a password reset OTP has been sent"}


# @router.post("/reset-password")
# async def reset_password(payload: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
#     valid = await verify_cached_otp(f"reset:{payload.email}", payload.otp)
#     if not valid:
#         raise HTTPException(status_code=400, detail="Invalid or expired OTP")
#     result = await db.execute(select(User).where(User.email == payload.email))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")
#     user.password_hash = get_password_hash(payload.new_password)
#     user.password_changed_at = datetime.now(timezone.utc)
#     user.failed_attempts = 0
#     user.locked_until = None
#     db.add(AuditLog(user_id=user.user_id, action_type="PASSWORD_RESET", entity_type="USER", entity_id=str(user.user_id)))
#     await db.commit()
#     return {"message": "Password reset successfully"}


# @router.post("/refresh", response_model=TokenResponse)
# async def refresh_token(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
#     try:
#         data = decode_token(payload.refresh_token)
#         if data.get("type") != "refresh":
#             raise HTTPException(status_code=401, detail="Invalid refresh token")
#         user_id = data.get("sub")
#     except Exception:
#         raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
#     result = await db.execute(select(User).where(User.user_id == user_id))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=404, detail="User not found")
#     access_token = create_access_token({"sub": str(user.user_id)}, role=user.user_type)
#     refresh_token_new = create_refresh_token({"sub": str(user.user_id)})
#     return TokenResponse(access_token=access_token, refresh_token=refresh_token_new, user_id=user.user_id, role=user.role)


# @router.post("/2fa/enable")
# async def enable_2fa(db: AsyncSession = Depends(get_db)):
#     return {"message": "Use the /2fa/enable endpoint with Bearer token"}