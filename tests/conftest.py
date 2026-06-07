import os
import uuid
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession

from app.database import get_session
from app.main import app
from app.models import Base, Wallet

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://app:secret@localhost:5432/wallets_test",
)


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    engine = create_async_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def session(setup_database) -> AsyncGenerator[AsyncSession, None]:
    engine = setup_database
    TestSession = async_sessionmaker(engine, expire_on_commit=False)
    async with TestSession() as s:
        yield s


@pytest_asyncio.fixture
async def client(setup_database) -> AsyncGenerator[AsyncClient, None]:
    engine = setup_database
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session():
        async with TestSession() as s:
            yield s

    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def wallet(session: AsyncSession) -> Wallet:
    w = Wallet(id=uuid.uuid4(), balance=1000)
    session.add(w)
    await session.commit()
    await session.refresh(w)
    return w


@pytest_asyncio.fixture
async def empty_wallet(session: AsyncSession) -> Wallet:
    w = Wallet(id=uuid.uuid4(), balance=0)
    session.add(w)
    await session.commit()
    await session.refresh(w)
    return w