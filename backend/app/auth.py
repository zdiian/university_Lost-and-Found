import os
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException
from pwdlib import PasswordHash


password_hash = PasswordHash.recommended()
unknown_user_hash = password_hash.hash("campus-login-placeholder")


def jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret.encode()) < 32:
        raise RuntimeError("Set JWT_SECRET to at least 32 bytes in backend/.env")
    return secret


def unauthorized(message: str) -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def create_token(user_id: int) -> str:
    expires_at = datetime.now(UTC) + timedelta(hours=2)
    return jwt.encode({"sub": str(user_id), "exp": expires_at}, jwt_secret(), algorithm="HS256")


def read_token(token: str) -> int:
    try:
        claims = jwt.decode(token, jwt_secret(), algorithms=["HS256"], options={"require": ["sub", "exp"]})
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise unauthorized("登录已失效，请重新登录") from error
