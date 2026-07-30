"""Authentication service: user registration and login business logic."""

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest


class AuthError(Exception):
    """Raised for authentication/registration failures with a user-safe message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def register_user(db: Session, payload: UserRegisterRequest) -> TokenResponse:
    """Create a new user account and return an access token."""
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise AuthError("An account with this email already exists.", status_code=409)

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=user)                          


def login_user(db: Session, payload: UserLoginRequest) -> TokenResponse:
    """Validate credentials and return an access token."""
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthError("Invalid email or password.", status_code=401)

    token = create_access_token(subject=user.id)
    return TokenResponse(access_token=token, user=user)                          
