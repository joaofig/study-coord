from unittest.mock import AsyncMock, Mock, patch

import pytest
from src.repositories.postgres import client as client_module

TEST_POSTGRES_URL = "postgresql://test:test@localhost/test"
INITIALIZATION_ERROR_MESSAGE = "database setup failed"


@pytest.mark.asyncio
async def test_get_postgres_client_initializes_connection_before_returning(monkeypatch):
    monkeypatch.setenv("POSTGRES_URL", TEST_POSTGRES_URL)
    connection = Mock()
    initialize = AsyncMock()
    connect = AsyncMock(return_value=connection)

    with (
        patch.object(client_module.psycopg.AsyncConnection, "connect", connect),
        patch.object(client_module, "initialize_database", initialize),
    ):
        result = await client_module.get_postgres_client()

    assert result is connection
    connect.assert_awaited_once_with(TEST_POSTGRES_URL)
    initialize.assert_awaited_once_with(connection)


@pytest.mark.asyncio
async def test_get_postgres_client_closes_connection_if_initialization_fails(
    monkeypatch,
):
    monkeypatch.setenv("POSTGRES_URL", TEST_POSTGRES_URL)
    connection = AsyncMock()
    initialize = AsyncMock(side_effect=RuntimeError(INITIALIZATION_ERROR_MESSAGE))
    connect = AsyncMock(return_value=connection)

    with (
        patch.object(client_module.psycopg.AsyncConnection, "connect", connect),
        patch.object(client_module, "initialize_database", initialize),
        pytest.raises(RuntimeError, match=INITIALIZATION_ERROR_MESSAGE),
    ):
        await client_module.get_postgres_client()

    connection.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_postgres_connection_does_not_initialize_database(monkeypatch):
    monkeypatch.setenv("POSTGRES_URL", TEST_POSTGRES_URL)
    connection = AsyncMock()
    connect = AsyncMock(return_value=connection)
    initialize = AsyncMock()

    with (
        patch.object(client_module.psycopg.AsyncConnection, "connect", connect),
        patch.object(client_module, "initialize_database", initialize),
    ):
        result = await client_module.get_postgres_connection()

    assert result is connection
    connect.assert_awaited_once_with(TEST_POSTGRES_URL)
    initialize.assert_not_awaited()
