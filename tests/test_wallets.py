import asyncio
import uuid
from decimal import Decimal

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database import get_session
from app.main import app as fastapi_app
from app.models import Wallet

pytestmark = pytest.mark.asyncio


def make_client(engine):
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session():
        async with TestSession() as s:
            yield s

    fastapi_app.dependency_overrides[get_session] = override_get_session
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=fastapi_app),
        base_url="http://test",
    )


async def test_get_balance_ok(client: AsyncClient, wallet: Wallet):
    response = await client.get(f"/api/v1/wallets/{wallet.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["wallet_id"] == str(wallet.id)
    assert Decimal(body["balance"]) == wallet.balance


async def test_get_balance_not_found(client: AsyncClient):
    response = await client.get(f"/api/v1/wallets/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Wallet not found"


async def test_get_balance_invalid_uuid(client: AsyncClient):
    response = await client.get("/api/v1/wallets/not-a-uuid")

    assert response.status_code == 422


async def test_deposit_ok(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "DEPOSIT", "amount": "500.00"},
    )

    assert response.status_code == 200
    body = response.json()
    assert Decimal(body["balance"]) == Decimal("1500.00")


async def test_deposit_updates_db(client: AsyncClient, wallet: Wallet, session: AsyncSession):
    await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "DEPOSIT", "amount": "250"},
    )

    await session.refresh(wallet)
    assert wallet.balance == Decimal("1250.00")


async def test_deposit_wallet_not_found(client: AsyncClient):
    response = await client.post(
        f"/api/v1/wallets/{uuid.uuid4()}/operation",
        json={"operation_type": "DEPOSIT", "amount": "100"},
    )

    assert response.status_code == 404


async def test_withdraw_ok(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "WITHDRAW", "amount": "300"},
    )

    assert response.status_code == 200
    body = response.json()
    assert Decimal(body["balance"]) == Decimal("700.00")


async def test_withdraw_exact_balance(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "WITHDRAW", "amount": "1000"},
    )

    assert response.status_code == 200
    assert Decimal(response.json()["balance"]) == Decimal("0.00")


async def test_withdraw_insufficient_funds(client: AsyncClient, empty_wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{empty_wallet.id}/operation",
        json={"operation_type": "WITHDRAW", "amount": "1"},
    )

    assert response.status_code == 422
    assert "Insufficient funds" in response.json()["detail"]


async def test_withdraw_wallet_not_found(client: AsyncClient):
    response = await client.post(
        f"/api/v1/wallets/{uuid.uuid4()}/operation",
        json={"operation_type": "WITHDRAW", "amount": "100"},
    )

    assert response.status_code == 404


async def test_operation_zero_amount(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "DEPOSIT", "amount": "0"},
    )

    assert response.status_code == 422


async def test_operation_negative_amount(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "DEPOSIT", "amount": "-50"},
    )

    assert response.status_code == 422


async def test_operation_invalid_type(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "TRANSFER", "amount": "100"},
    )

    assert response.status_code == 422


async def test_operation_missing_fields(client: AsyncClient, wallet: Wallet):
    response = await client.post(
        f"/api/v1/wallets/{wallet.id}/operation",
        json={"operation_type": "DEPOSIT"},
    )

    assert response.status_code == 422


async def test_concurrent_deposits(setup_database):
    engine = setup_database
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async with TestSession() as s:
        wallet = Wallet(id=uuid.uuid4(), balance=Decimal("0"))
        s.add(wallet)
        await s.commit()
        wallet_id = wallet.id

    n = 20
    amount = Decimal("10")

    async def deposit():
        async with make_client(engine) as ac:
            return await ac.post(
                f"/api/v1/wallets/{wallet_id}/operation",
                json={"operation_type": "DEPOSIT", "amount": str(amount)},
            )

    responses = await asyncio.gather(*[deposit() for _ in range(n)])
    assert all(r.status_code == 200 for r in responses)

    async with TestSession() as s:
        result = await s.get(Wallet, wallet_id)
        assert result.balance == amount * n


async def test_concurrent_withdrawals_no_overdraft(setup_database):
    engine = setup_database
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async with TestSession() as s:
        wallet = Wallet(id=uuid.uuid4(), balance=Decimal("100"))
        s.add(wallet)
        await s.commit()
        wallet_id = wallet.id

    n = 20

    async def withdraw():
        async with make_client(engine) as ac:
            return await ac.post(
                f"/api/v1/wallets/{wallet_id}/operation",
                json={"operation_type": "WITHDRAW", "amount": "10"},
            )

    responses = await asyncio.gather(*[withdraw() for _ in range(n)])

    successes = [r for r in responses if r.status_code == 200]
    failures = [r for r in responses if r.status_code == 422]

    assert len(successes) == 10
    assert len(failures) == 10

    async with TestSession() as s:
        result = await s.get(Wallet, wallet_id)
        assert result.balance == Decimal("0.00")