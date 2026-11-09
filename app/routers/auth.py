from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse
from app.core.security import hash_password
from app.schemas.user import UserLogin, TokenResponse
from app.core.security import verify_password, create_access_token,verify_access_token
from app.core.dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

@router.post("/register",response_model=UserResponse,status_code=status.HTTP_201_CREATED)
async def register_user(user_data:UserCreate,db:AsyncSession=Depends(get_db)):
    statement = select(User).where(User.email == user_data.email)
    result=await db.execute(statement)
    existing_user=result.scalar_one_or_none()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )
    
    hashed_password=hash_password(user_data.password)
    user=User(username=user_data.username,email=user_data.email,password_hash=hashed_password)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

@router.post("/login",response_model=TokenResponse)
async def login_user(user_data:UserLogin,db:AsyncSession=Depends(get_db)):
    statement=select(User).where(User.email==user_data.email)
    result=await db.execute(statement)
    existing_user=result.scalar_one_or_none()
    if existing_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail='Email or password is invalid')
    is_valid=verify_password(user_data.password,existing_user.password_hash)
    if not is_valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail='Email or password is invalid')
    token=create_access_token({"sub":str(existing_user.id)})
    return {
        "access_token": token,
        "token_type": "bearer"
    }
    
    
@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    return current_user