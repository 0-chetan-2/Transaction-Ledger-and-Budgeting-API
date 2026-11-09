from pwdlib import PasswordHash
from datetime import datetime,timedelta,timezone
from jose import jwt
from jose.exceptions import JWTError
from app.core.config import settings
from fastapi import HTTPException, status
Password_hash=PasswordHash.recommended()
def hash_password(plain_password : str)->str:
    return Password_hash.hash(password=plain_password)

def verify_password(plain_password: str ,hashed_password:str)->bool:
    return Password_hash.verify(plain_password,hashed_password)
        
def create_access_token(data: dict)->str:
    to_encode=data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    to_encode.update({"exp": expire})
    token = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.algorithm
    )
    return token


def verify_access_token(token:str)-> dict:
    exception=HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials"
    )
    try:
        payload=jwt.decode(token,settings.secret_key,algorithms=[settings.algorithm])
        user_id:str=payload.get('sub') # type: ignore
        if not isinstance(user_id, str) or not user_id:
            raise exception
        if user_id is None:
            raise exception
    except JWTError:
        raise exception
    return payload
         