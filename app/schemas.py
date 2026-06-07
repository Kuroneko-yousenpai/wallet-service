from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, field_validator


class OperationType(str, Enum):
    deposit = "DEPOSIT"
    withdraw = "WITHDRAW"


class WalletOperationRequest(BaseModel):
    operation_type: OperationType
    amount: Decimal

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be positive")
        return v


class WalletBalanceResponse(BaseModel):
    wallet_id: UUID
    balance: Decimal

    model_config = {"from_attributes": True}
