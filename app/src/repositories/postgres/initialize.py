from pathlib import Path

from loguru import logger
from psycopg import AsyncConnection


SQL_DIRECTORY = (
    Path(__file__).resolve().parents[4] / "db" / "sevalla" / "initialization"
)
ADVISORY_LOCK_KEYS = (318_042, 1)
ADVISORY_LOCK_SQL = "SELECT pg_advisory_xact_lock(%s, %s)"


def get_sql_files(sql_directory: Path = SQL_DIRECTORY) -> list[Path]:
    if not sql_directory.is_dir():
        raise FileNotFoundError(
            f"SQL initialization directory does not exist: {sql_directory}"
        )

    sql_files = sorted(sql_directory.glob("*.sql"))
    if not sql_files:
        raise FileNotFoundError(
            f"No SQL initialization scripts found in {sql_directory}"
        )
    return sql_files


async def initialize_database(
    connection: AsyncConnection, sql_directory: Path = SQL_DIRECTORY
) -> None:
    sql_files = get_sql_files(sql_directory)

    async with connection.transaction(), connection.cursor() as cursor:
        await cursor.execute(ADVISORY_LOCK_SQL, ADVISORY_LOCK_KEYS)
        for sql_file in sql_files:
            logger.info(f"Executing SQL file: {sql_file.name}")
            await cursor.execute(sql_file.read_text(encoding="utf-8"))
