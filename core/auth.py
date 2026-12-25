"""현재 사용자. Firebase 설정이 없으면 게스트(첫 번째 사용자)를 쓴다."""

import hashlib
import secrets

import bcrypt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.cloud import firebase_project, verify_firebase_token
from database import get_db
from models import User


def current_user(authorization: str = Header(None), db: Session = Depends(get_db)) -> User:
    if not firebase_project():
        user = db.query(User).order_by(User.id).first()
        if not user:
            raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다")
        return user

    try:
        scheme, token = (authorization or "").split(" ", 1)
        if scheme.lower() != "bearer":
            raise ValueError("no bearer token")
        uid = verify_firebase_token(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다")

    username = "fb:" + hashlib.sha256(uid.encode()).hexdigest()[:40]
    user = db.query(User).filter(User.username == username).first()
    if user:
        return user
    # 비밀번호 로그인을 할 수 없도록 임의 값을 저장한다.
    hashed = bcrypt.hashpw(secrets.token_bytes(32), bcrypt.gensalt()).decode()
    user = User(username=username, password_hash=hashed)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # 같은 사용자의 첫 요청이 동시에 들어온 경우
        db.rollback()
        return db.query(User).filter(User.username == username).one()
    db.refresh(user)
    return user
