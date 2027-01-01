import re
from pathlib import Path

import pytest
from src.repositories.postgres.initialize import get_sql_files, initialize_database

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SQL_DIRECTORY = PROJECT_ROOT / "db" / "sevalla" / "initialization"
SCRIPT_DIRECTORY_NAME = "sql"
FIRST_SCRIPT_PREFIX = 10
SCRIPT_PREFIX_INCREMENT = 10
EXPECTED_SCRIPT_COUNT = 29
ADVISORY_LOCK_SQL = "SELECT pg_advisory_xact_lock(%s, %s)"
ADVISORY_LOCK_KEYS = (318_042, 1)
FIRST_TEST_STATEMENT = "SELECT 1;"
SECOND_TEST_STATEMENT = "SELECT 2;"
FAILING_TEST_STATEMENT = "INVALID SQL;"
EXPECTED_TABLES = (
    "user",
    "api_key",
    "study",
    "patient",
    "researcher",
    "study_researcher",
    "adverse_event",
    "monitoring",
    "protocol",
    "visit",
)


class AsyncContextManager:
    def __init__(self, value):
        self.value = value
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, exc_type, exc_value, traceback):
        self.committed = exc_type is None
        self.rolled_back = exc_type is not None
        return False


class RecordingCursor:
    def __init__(self, failing_statement=None):
        self.executed = []
        self.failing_statement = failing_statement

    async def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if sql == self.failing_statement:
            raise RuntimeError("SQL execution failed")


class RecordingConnection:
    def __init__(self, cursor):
        self.cursor_instance = cursor
        self.transaction_context = AsyncContextManager(self)

    def transaction(self):
        return self.transaction_context

    def cursor(self):
        return AsyncContextManager(self.cursor_instance)


def write_script(directory: Path, name: str, sql: str) -> Path:
    script = directory / name
    script.write_text(sql, encoding="utf-8")
    return script


def test_get_sql_files_returns_scripts_in_lexical_order(tmp_path):
    sql_directory = tmp_path / SCRIPT_DIRECTORY_NAME
    sql_directory.mkdir()
    second_script = write_script(sql_directory, "020_second.sql", SECOND_TEST_STATEMENT)
    first_script = write_script(sql_directory, "010_first.sql", FIRST_TEST_STATEMENT)
    write_script(sql_directory, "notes.txt", "not SQL")

    assert get_sql_files(sql_directory) == [first_script, second_script]


def test_get_sql_files_fails_when_directory_has_no_sql_scripts(tmp_path):
    sql_directory = tmp_path / SCRIPT_DIRECTORY_NAME
    sql_directory.mkdir()

    with pytest.raises(FileNotFoundError, match="No SQL initialization scripts"):
        get_sql_files(sql_directory)


def test_get_sql_files_fails_when_directory_does_not_exist(tmp_path):
    sql_directory = tmp_path / SCRIPT_DIRECTORY_NAME

    with pytest.raises(FileNotFoundError, match="SQL initialization directory"):
        get_sql_files(sql_directory)


@pytest.mark.asyncio
async def test_initialize_database_executes_scripts_in_order_inside_transaction(
    tmp_path,
):
    sql_directory = tmp_path / SCRIPT_DIRECTORY_NAME
    sql_directory.mkdir()
    write_script(sql_directory, "020_second.sql", SECOND_TEST_STATEMENT)
    write_script(sql_directory, "010_first.sql", FIRST_TEST_STATEMENT)
    cursor = RecordingCursor()
    connection = RecordingConnection(cursor)

    await initialize_database(connection, sql_directory)

    assert cursor.executed == [
        (ADVISORY_LOCK_SQL, ADVISORY_LOCK_KEYS),
        (FIRST_TEST_STATEMENT, None),
        (SECOND_TEST_STATEMENT, None),
    ]
    assert connection.transaction_context.committed
    assert not connection.transaction_context.rolled_back


@pytest.mark.asyncio
async def test_initialize_database_rolls_back_if_a_script_fails(tmp_path):
    sql_directory = tmp_path / SCRIPT_DIRECTORY_NAME
    sql_directory.mkdir()
    write_script(sql_directory, "010_first.sql", FIRST_TEST_STATEMENT)
    write_script(sql_directory, "020_failure.sql", FAILING_TEST_STATEMENT)
    cursor = RecordingCursor(failing_statement=FAILING_TEST_STATEMENT)
    connection = RecordingConnection(cursor)

    with pytest.raises(RuntimeError, match="SQL execution failed"):
        await initialize_database(connection, sql_directory)

    assert connection.transaction_context.rolled_back
    assert not connection.transaction_context.committed


def test_bundled_scripts_are_single_statement_and_dependency_ordered():
    sql_files = get_sql_files(SQL_DIRECTORY)
    assert len(sql_files) == EXPECTED_SCRIPT_COUNT
    prefixes = [
        int(re.match(r"(\d{3})_", script.name).group(1)) for script in sql_files
    ]
    sql_statements = [script.read_text(encoding="utf-8") for script in sql_files]
    created_tables = []
    for statement in sql_statements:
        table_match = re.search(
            r'CREATE TABLE IF NOT EXISTS public\.(?:"([^"]+)"|([a-z_]+))',
            statement,
        )
        if table_match is not None:
            created_tables.append(table_match.group(1) or table_match.group(2))

    assert prefixes[0] == FIRST_SCRIPT_PREFIX
    assert all(
        current - previous == SCRIPT_PREFIX_INCREMENT
        for previous, current in zip(prefixes, prefixes[1:], strict=False)
    )
    assert all(statement.count(";") == 1 for statement in sql_statements)
    assert tuple(created_tables) == EXPECTED_TABLES
    assert "DROP TABLE" not in "\n".join(sql_statements).upper()
    assert "OWNER TO POSTGRES" not in "\n".join(sql_statements).upper()
    assert "ON CONFLICT" in "\n".join(sql_statements).upper()
