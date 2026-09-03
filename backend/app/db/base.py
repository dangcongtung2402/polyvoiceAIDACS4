from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import model metadata for Alembic autogeneration.
from app import models  # noqa: E402, F401
