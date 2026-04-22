# from fastapi import Depends, HTTPException, status
# from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
# from sqlalchemy.ext.asyncio import AsyncSession
# from sqlalchemy import select
# from jose import JWTError
# from datetime import datetime, timezone

# from app.db.database import get_db
# from app.models.models import User, Session
# from app.core.security import decode_token

# bearer_scheme = HTTPBearer()


# async def get_current_user(
#     credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
#     db: AsyncSession = Depends(get_db),
# ) -> User:
#     token = credentials.credentials
#     credentials_exception = HTTPException(
#         status_code=status.HTTP_401_UNAUTHORIZED,
#         detail="Could not validate credentials",
#         headers={"WWW-Authenticate": "Bearer"},
#     )
#     try:
#         payload = decode_token(token)
#         user_id: int = payload.get("sub")
#         token_type: str = payload.get("type")
#         if user_id is None or token_type != "access":
#             raise credentials_exception
#     except JWTError:
#         raise credentials_exception

#     # Validate session is active
#     session_result = await db.execute(
#         select(Session).where(Session.token == token, Session.is_active == True)
#     )
#     session = session_result.scalar_one_or_none()
#     if not session or session.expiry_time < datetime.now(timezone.utc):
#         raise credentials_exception
#     result = await db.execute(select(User).where(User.user_id == user_id))
#     user = result.scalar_one_or_none()
#     if user is None:
#         raise credentials_exception
#     if not user.is_verified:
#         raise HTTPException(status_code=403, detail="Email not verified")
#     return user


# async def get_current_active_admin(
#     current_user: User = Depends(get_current_user),
# ) -> User:
#     if current_user.user_type != "admin":
#         raise HTTPException(status_code=403, detail="Admin privileges required")
#     return current_user


# async def get_premium_user(
#     current_user: User = Depends(get_current_user),
# ) -> User:
#     if current_user.subscription_type not in ("monthly", "annual"):
#         raise HTTPException(
#             status_code=status.HTTP_402_PAYMENT_REQUIRED,
#             detail="Premium subscription required for this feature",
#         )
#     return current_user











from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from jose import JWTError
from datetime import datetime, timezone

from app.db.database import get_db
from app.models.models import User, Session
from app.core.security import decode_token

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
        user_id_raw = payload.get("sub")
        token_type: str = payload.get("type")
        if user_id_raw is None or token_type != "access":
            raise credentials_exception
        user_id = int(user_id_raw)          # ← fix: cast string → int
    except (JWTError, ValueError, TypeError):
        raise credentials_exception

    # Validate session is active
    session_result = await db.execute(
        select(Session).where(Session.token == token, Session.is_active == True)
    )
    session = session_result.scalar_one_or_none()
    if not session or session.expiry_time.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise credentials_exception

    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_exception
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    return user


async def get_current_active_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.user_type != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return current_user


async def get_premium_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.subscription_type not in ("monthly", "annual"):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Premium subscription required for this feature",
        )
    return current_user