from fastapi import APIRouter, status, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from src.core.database import get_db, AsyncSession
from src.auth.models import User
from src.auth.schemas import UserCreate, UserResponse
from src.auth.dependencies import get_current_active_user
from src.auth.service import get_user_by_email, create_user, authenticate_user, create_access_token

try:
    from sqlalchemy.exc import IntegrityError
except ImportError:
    IntegrityError = ValueError  # type: ignore

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new system user",
    description="Registers a new user and hashes credentials securely.",
)
async def register_user(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> dict:
    existing_user = await get_user_by_email(db, payload.email)
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    try:
        new_user = await create_user(db, payload)
    except (IntegrityError, ValueError):
        if db is not None and hasattr(db, "rollback"):
            await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or username already registered")
    return {
        "id": new_user.id,
        "first_name": new_user.first_name,
        "username": new_user.username,
        "email": new_user.email,
        "age": new_user.age,
        "role": getattr(new_user, "role", "operator"),
        "is_active": new_user.is_active,
        "created_at": new_user.created_at,
    }


@router.post("/token", summary="Obtain a JWT access token")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> dict:
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(
        subject=str(user.id),
        role=getattr(user, "role", "operator"),
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_active_user)) -> dict:
    return {
        "id": current_user.id,
        "first_name": current_user.first_name,
        "username": current_user.username,
        "email": current_user.email,
        "age": current_user.age,
        "role": getattr(current_user, "role", "operator"),
        "is_active": current_user.is_active,
        "created_at": current_user.created_at,
    }
