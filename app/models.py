import uuid

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, Column, DateTime, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Wallet(Base):
    __tablename__ = "wallets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    balance = Column(Numeric(precision=18, scale=2), nullable=False, default=0)
    created_at = Column(DateTime, server_default=sa.func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=sa.func.now(), server_onupdate=sa.FetchedValue(), nullable=False)

    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_wallets_balance_non_negative"),
    )
