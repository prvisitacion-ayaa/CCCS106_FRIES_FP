
"""SQLAlchemy model for Learn2Earn notes."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Note(Base):
    """Stores academic notes uploaded by users."""

    __tablename__ = "notes"

    __table_args__ = (
        CheckConstraint(
            "status IN ('Draft', 'Pending', 'Approved', 'Rejected', 'Archived')",
            name="ck_notes_status",
        ),
        Index("idx_notes_owner", "owner_id"),
        Index("idx_notes_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    course: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    level: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    content: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    file_name: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    file_path: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    keywords: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Draft",
        server_default="Draft",
    )
    accuracy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    points_awarded: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    reviewer_comment: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    owner = relationship("User", backref="notes")
