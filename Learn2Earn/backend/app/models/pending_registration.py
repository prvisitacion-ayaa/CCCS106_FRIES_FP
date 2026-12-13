
"""SQLAlchemy model for pending student registrations."""

from sqlalchemy import Float, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PendingRegistration(Base):
    """Stores registration details while email verification is pending."""

    __tablename__ = "pending_registrations"

    __table_args__ = (
        Index(
            "uq_pending_registrations_email_lower",
            text("lower(email)"),
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    salt: Mapped[str] = mapped_column(Text, nullable=False)
    course: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    year_level: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    code_salt: Mapped[str] = mapped_column(Text, nullable=False)
    created_ts: Mapped[float] = mapped_column(Float, nullable=False)
    expires_ts: Mapped[float] = mapped_column(Float, nullable=False)
    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
