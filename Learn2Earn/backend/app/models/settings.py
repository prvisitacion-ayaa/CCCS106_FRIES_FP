
"""SQLAlchemy model for user settings."""

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Setting(Base):
    """Stores individual user preferences."""

    __tablename__ = "settings"

    user_id: Mapped[int] = mapped_column(
        primary_key=True,
    )
    key: Mapped[str] = mapped_column(
        Text,
        primary_key=True,
    )
    value: Mapped[str] = mapped_column(Text, nullable=False)
