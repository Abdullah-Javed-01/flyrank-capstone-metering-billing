from sqlalchemy import BigInteger, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
    )
    api_call_limit: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    ai_token_limit: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    stripe_price_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
