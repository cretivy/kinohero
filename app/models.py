from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlayerProfile(Base):
    __tablename__ = "player_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    username: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gender: Mapped[str] = mapped_column(String(16), nullable=False)
    answers: Mapped[list[int] | dict] = mapped_column(JSON, nullable=False)
    inviter_telegram_id: Mapped[int | None] = mapped_column(BigInteger, index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingReferral(Base):
    __tablename__ = "pending_referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invited_telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    inviter_telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DuelMatch(Base):
    __tablename__ = "duel_matches"
    __table_args__ = (
        UniqueConstraint("inviter_telegram_id", "friend_telegram_id", name="uq_inviter_friend"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inviter_telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    friend_telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    inviter_name: Mapped[str] = mapped_column(String(120), nullable=False)
    friend_name: Mapped[str] = mapped_column(String(120), nullable=False)
    duel_type: Mapped[str] = mapped_column(String(16), nullable=False)
    role_1: Mapped[str] = mapped_column(String(150), nullable=False)
    role_2: Mapped[str] = mapped_column(String(150), nullable=False)
    movie_title: Mapped[str] = mapped_column(String(200), nullable=False)
    match_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    emoji: Mapped[str] = mapped_column(String(16), default="⚔️")
    verdict: Mapped[str] = mapped_column(Text, nullable=False)
    is_revealed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RevealPurchase(Base):
    __tablename__ = "reveal_purchases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    duel_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    charge_id: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
