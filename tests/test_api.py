"""
Integration tests for AI Personal Assistant API.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.main import app
from app.db.database import Base, get_db

TEST_DB_URL = "postgresql+asyncpg://postgres:password@localhost:5432/ai_assistant_test"

test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        yield session
        await session.rollback()

app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


# ─── Registration & Login ─────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Test User",
        "email": "testuser@example.com",
        "password": "TestPass@123",
    })
    assert resp.status_code == 201
    assert "verify" in resp.json()["message"].lower()


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    data = {"name": "Dup", "email": "dup@example.com", "password": "TestPass@123"}
    await client.post("/api/v1/auth/register", json=data)
    resp = await client.post("/api/v1/auth/register", json=data)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_register_weak_password(client):
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Weak", "email": "weak@example.com", "password": "password"
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_login_unverified(client):
    await client.post("/api/v1/auth/register", json={
        "name": "Unverified", "email": "unverified@example.com", "password": "TestPass@123"
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "unverified@example.com", "password": "TestPass@123"
    })
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "testuser@example.com", "password": "WrongPass@999"
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_health_check(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_forgot_password_always_200(client):
    resp = await client.post("/api/v1/auth/forgot-password", json={
        "email": "nonexistent@example.com"
    })
    assert resp.status_code == 200


# ─── Tasks (requires auth) ────────────────────────────────────────────────────
@pytest.mark.asyncio
async def test_create_task_unauthenticated(client):
    resp = await client.post("/api/v1/tasks/", json={
        "title": "Test", "description": "desc"
    })
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_dashboard_requires_admin(client):
    resp = await client.get("/api/v1/admin/dashboard")
    assert resp.status_code == 403
