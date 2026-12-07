from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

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


def _is_email_unique_violation(error: IntegrityError) -> bool:
    original_error = error.orig
    inspected_errors = set()

    while original_error is not None and id(original_error) not in inspected_errors:
        inspected_errors.add(id(original_error))
        diagnostic = getattr(original_error, "diag", None)
        constraint_name = getattr(original_error, "constraint_name", None) or getattr(
            diagnostic, "constraint_name", None
        )
        sqlstate = getattr(original_error, "sqlstate", None) or getattr(
            original_error, "pgcode", None
        )
        if sqlstate == "23505" and constraint_name == "users_email_key":
            return True

        original_error = (
            getattr(original_error, "orig", None)
            or getattr(original_error, "__cause__", None)
            or getattr(original_error, "__context__", None)
        )

    return False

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

    try:
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        if isinstance(exc, IntegrityError) and _is_email_unique_violation(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered"
            ) from exc
        raise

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
