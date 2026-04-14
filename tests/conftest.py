import asyncio
import uuid
from collections.abc import AsyncGenerator, Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from uuid7 import uuid7

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import create_app
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.task import Task
from app.models.user import User

TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/biome_test"


def get_test_settings() -> Settings:
    return Settings(DATABASE_URL=TEST_DATABASE_URL)


test_engine = create_async_engine(TEST_DATABASE_URL, pool_size=5, max_overflow=10)
test_session_factory = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(scope="session")
def event_loop() -> asyncio.AbstractEventLoop:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
async def setup_db() -> AsyncGenerator[None]:
    # Import all models so Base.metadata is populated
    import app.models  # noqa: F401

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession]:
    async with test_session_factory() as session:
        async with session.begin():
            nested = await session.begin_nested()
            yield session
            if nested.is_active:
                await nested.rollback()
            await session.rollback()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient]:
    app = create_app()

    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db] = lambda: db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def create_user(db_session: AsyncSession) -> Callable[..., User]:
    async def _create(
        email: str | None = None,
        name: str = "Test User",
    ) -> User:
        if email is None:
            email = f"user-{uuid7()}@example.com"
        user = User(
            id=uuid7(),
            email=email,
            name=name,
        )
        db_session.add(user)
        await db_session.flush()
        return user

    return _create


@pytest.fixture
async def auth_client(
    db_session: AsyncSession,
    create_user: Callable[..., User],
) -> AsyncGenerator[httpx.AsyncClient]:
    user = await create_user(email="auth@example.com", name="Auth User")
    access_token = create_access_token(user.id)

    app = create_app()

    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db] = lambda: db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        cookies={"access_token": access_token},
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
async def create_org(
    db_session: AsyncSession,
    create_user: Callable[..., User],
) -> Callable[..., Organization]:
    async def _create(
        user: User | None = None,
        name: str = "Test Org",
        slug: str | None = None,
    ) -> Organization:
        if user is None:
            user = await create_user()
        if slug is None:
            slug = f"test-org-{uuid7()}"
        org = Organization(id=uuid7(), name=name, slug=slug)
        db_session.add(org)
        await db_session.flush()

        member = OrganizationMember(
            id=uuid7(),
            organization_id=org.id,
            user_id=user.id,
            role="owner",
        )
        db_session.add(member)
        await db_session.flush()
        return org

    return _create


@pytest.fixture
async def create_task(
    db_session: AsyncSession,
) -> Callable[..., Task]:
    async def _create(
        organization_id: uuid.UUID,
        title: str = "Test Task",
        status: str = "todo",
        priority: str | None = None,
        assignee_id: uuid.UUID | None = None,
    ) -> Task:
        task = Task(
            id=uuid7(),
            organization_id=organization_id,
            title=title,
            status=status,
            priority=priority,
            assignee_id=assignee_id,
            version=1,
        )
        db_session.add(task)
        await db_session.flush()
        return task

    return _create
