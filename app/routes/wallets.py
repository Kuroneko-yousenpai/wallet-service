import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Wallet
from app.schemas import OperationType, WalletBalanceResponse, WalletOperationRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/wallets", tags=["wallets"])


@router.post("/{wallet_id}/operation", response_model=WalletBalanceResponse)
async def wallet_operation(
    wallet_id: UUID,
    data: WalletOperationRequest,
    session: AsyncSession = Depends(get_session),
) -> WalletBalanceResponse:
    result = await session.execute(
        select(Wallet).where(Wallet.id == wallet_id).with_for_update()
    )
    wallet = result.scalar_one_or_none()

    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")

    if data.operation_type == OperationType.withdraw:
        if wallet.balance < data.amount:
            logger.warning(
                "withdraw rejected: wallet_id=%s balance=%s requested=%s",
                wallet_id,
                wallet.balance,
                data.amount,
            )
            raise HTTPException(status_code=422, detail="Insufficient funds")
        wallet.balance = wallet.balance - data.amount
    else:
        wallet.balance = wallet.balance + data.amount

    await session.commit()
    await session.refresh(wallet)

    logger.info(
        "operation=%s wallet_id=%s amount=%s new_balance=%s",
        data.operation_type.value,
        wallet_id,
        data.amount,
        wallet.balance,
    )

    return WalletBalanceResponse(wallet_id=wallet.id, balance=wallet.balance)


@router.get("/{wallet_id}", response_model=WalletBalanceResponse)
async def get_wallet_balance(
    wallet_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> WalletBalanceResponse:
    wallet = await session.get(Wallet, wallet_id)

    if not wallet:
        logger.warning("balance requested for unknown wallet_id=%s", wallet_id)
        raise HTTPException(status_code=404, detail="Wallet not found")

    return WalletBalanceResponse(wallet_id=wallet.id, balance=wallet.balance)
