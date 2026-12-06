import os

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from deps import get_current_user
from models import User
from schemas import ChangePasswordRequest, LoginRequest, RegisterRequest
from security import (
    JWT_EXPIRE_MINUTES,
    create_token,
    decrypt_text,
    encrypt_text,
    hash_password,
    verify_password,
)

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(User.email == data.email))
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        phone_encrypted=encrypt_text(data.phone),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "success": True,
        "data": {"id": user.id, "email": user.email, "role": user.role},
    }


@router.post("/login")
def login(data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token(user.id, user.role)
    response.set_cookie(
        key="token",
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        max_age=JWT_EXPIRE_MINUTES * 60,
    )
    return {
        "success": True,
        "data": {"id": user.id, "email": user.email, "role": user.role},
    }


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        key="token", httponly=True, secure=COOKIE_SECURE, samesite="strict"
    )
    return {"success": True, "data": {"message": "Logged out"}}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    phone = decrypt_text(user.phone_encrypted) if user.phone_encrypted else None
    return {
        "success": True,
        "data": {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "phone": phone,
        },
    }


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"success": True, "data": {"message": "Password changed"}}