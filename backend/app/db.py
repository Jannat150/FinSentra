"""Alerts and case management. PostgreSQL via DATABASE_URL, SQLite for a zero-setup demo."""
import os
import time

from sqlalchemy import JSON, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./fraudlens.db"))
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[int] = mapped_column(Integer, index=True)
    user: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(32))
    target: Mapped[str] = mapped_column(String(64), default="")
    detail: Mapped[str] = mapped_column(String(200), default="")


def audit(user: str, action: str, target: str = "", detail: str = ""):
    with Session() as db:
        db.add(AuditLog(at=int(time.time()), user=user[:32], action=action, target=target[:64], detail=detail[:200]))
        db.commit()


class Alert(Base):
    __tablename__ = "alerts"
    txn_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    ts: Mapped[int] = mapped_column(Integer, index=True)
    payer: Mapped[str] = mapped_column(String(64), index=True)
    payee: Mapped[str] = mapped_column(String(64), index=True)
    amount: Mapped[float]
    city: Mapped[str] = mapped_column(String(32))
    channel: Mapped[str] = mapped_column(String(16))
    score: Mapped[int] = mapped_column(index=True)
    band: Mapped[str] = mapped_column(String(16))
    reasons: Mapped[list] = mapped_column(JSON)
    components: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(24), default="open")
    notes: Mapped[list] = mapped_column(JSON, default=list)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
