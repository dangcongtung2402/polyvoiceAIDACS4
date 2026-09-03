from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User, Video
from app.repositories import UserRepository
from app.schemas.auth import AuthResponse, UserResponse


class AuthService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @staticmethod
    def user_response(user: User) -> UserResponse:
        return UserResponse(
            id=str(user.id), email=user.email, display_name=user.display_name
        )

    def auth_response(self, user: User) -> AuthResponse:
        return AuthResponse(
            access_token=create_access_token(
                user.id,
                self._settings.SECRET_KEY,
                self._settings.ACCESS_TOKEN_EXPIRE_SECONDS,
            ),
            expires_in=self._settings.ACCESS_TOKEN_EXPIRE_SECONDS,
            user=self.user_response(user),
        )

    def register(
        self, db: Session, *, email: str, password: str, display_name: str
    ) -> AuthResponse:
        repository = UserRepository(db)
        if repository.get_by_email(email):
            raise ValueError("Email này đã được sử dụng")
        is_first_user = repository.count() == 0
        user = User(
            email=email,
            display_name=display_name,
            password_hash=hash_password(password),
        )
        try:
            repository.add(user)
            if is_first_user:
                db.execute(
                    update(Video).where(Video.user_id.is_(None)).values(user_id=user.id)
                )
            db.commit()
            db.refresh(user)
        except IntegrityError as error:
            db.rollback()
            raise ValueError("Email này đã được sử dụng") from error
        return self.auth_response(user)

    def login(self, db: Session, *, email: str, password: str) -> AuthResponse:
        user = UserRepository(db).get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise PermissionError("Email hoặc mật khẩu không đúng")
        if not user.is_active:
            raise PermissionError("Tài khoản đã bị vô hiệu hóa")
        return self.auth_response(user)
