import json
from datetime import date, datetime
from typing import Any

from loguru import logger
from psycopg.rows import dict_row
from src.repositories.postgres.client import get_postgres_connection

TABLE_COLUMNS = {
    "user": (
        "user_id",
        "user_name",
        "pass_hash",
        "user_role",
        "change_pass",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "api_key": (
        "api_key_id",
        "user_name",
        "api_key_hash",
        "key_name",
        "key_description",
        "valid_until",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "study": (
        "study_id",
        "protocol",
        "name",
        "sponsor",
        "start_date",
        "end_date",
        "protocol_visits",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "patient": (
        "patient_id",
        "study_id",
        "number",
        "name",
        "start_date",
        "exit_date",
        "status",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "researcher": (
        "researcher_id",
        "number",
        "name",
        "phone",
        "email",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "study_researcher": (
        "sr_id",
        "study_id",
        "researcher_id",
        "role",
        "study_comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "adverse_event": (
        "adverse_event_id",
        "study_id",
        "patient_id",
        "event_date",
        "event_type",
        "description",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "monitoring": (
        "monitoring_id",
        "study_id",
        "meeting_date",
        "monitor",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "protocol": (
        "protocol_id",
        "study_id",
        "title",
        "event_date",
        "description",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
    "visit": (
        "visit_id",
        "study_id",
        "patient_id",
        "visit_date",
        "visit_type",
        "comments",
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
    ),
}
TABLE_ID_COLUMNS = {
    "user": "user_id",
    "api_key": "api_key_id",
    "study": "study_id",
    "patient": "patient_id",
    "researcher": "researcher_id",
    "study_researcher": "sr_id",
    "adverse_event": "adverse_event_id",
    "monitoring": "monitoring_id",
    "protocol": "protocol_id",
    "visit": "visit_id",
}
TABLE_SQL_NAMES = {
    table: f'public."{table}"' if table == "user" else f"public.{table}"
    for table in TABLE_COLUMNS
}
ROOT_TABLE_KEYS = {
    "patient": "patients",
    "researcher": "researchers",
    "user": "users",
    "api_key": "api_keys",
}
NESTED_TABLE_KEYS = (
    ("patient", "patients"),
    ("study_researcher", "study_researchers"),
    ("visit", "visits"),
    ("adverse_event", "adverse_events"),
    ("monitoring", "monitoring"),
    ("protocol", "protocols"),
)
INSERT_ORDER = (
    "user",
    "api_key",
    "researcher",
    "study",
    "patient",
    "study_researcher",
    "adverse_event",
    "monitoring",
    "protocol",
    "visit",
)
TRUNCATE_ORDER = tuple(TABLE_COLUMNS)
DATE_COLUMNS = {
    ("api_key", "valid_until"),
    ("study", "start_date"),
    ("study", "end_date"),
    ("patient", "start_date"),
    ("patient", "exit_date"),
    ("adverse_event", "event_date"),
    ("monitoring", "meeting_date"),
    ("visit", "visit_date"),
}
DATETIME_COLUMNS = {
    (table, column)
    for table, columns in {
        "user": ("created_at", "updated_at"),
        "api_key": ("created_at", "updated_at"),
        "study": ("created_at", "updated_at"),
        "patient": ("created_at", "updated_at"),
        "researcher": ("created_at", "updated_at"),
        "study_researcher": ("created_at", "updated_at"),
        "adverse_event": ("created_at", "updated_at"),
        "monitoring": ("created_at", "updated_at"),
        "protocol": ("event_date", "created_at", "updated_at"),
        "visit": ("created_at", "updated_at"),
    }.items()
    for column in columns
}
FOREIGN_KEYS = {
    ("patient", "study_id"): "study",
    ("study_researcher", "study_id"): "study",
    ("study_researcher", "researcher_id"): "researcher",
    ("adverse_event", "study_id"): "study",
    ("adverse_event", "patient_id"): "patient",
    ("monitoring", "study_id"): "study",
    ("protocol", "study_id"): "study",
    ("visit", "study_id"): "study",
    ("visit", "patient_id"): "patient",
}


class BackupService:
    async def backup(self) -> str:
        connection = await get_postgres_connection()
        try:
            async with (
                connection.transaction(),
                connection.cursor(row_factory=dict_row) as cursor,
            ):
                await cursor.execute(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
                )
                rows_by_table = {}
                for table, id_column in TABLE_ID_COLUMNS.items():
                    await cursor.execute(
                        f'SELECT * FROM {TABLE_SQL_NAMES[table]} ORDER BY "{id_column}"'
                    )
                    rows_by_table[table] = await cursor.fetchall()
            return json.dumps(
                self._build_backup(rows_by_table), default=self._json_default
            )
        finally:
            await connection.close()

    @classmethod
    async def _truncate_tables(cls):
        connection = await get_postgres_connection()
        try:
            for table in TABLE_COLUMNS.keys():
                logger.info(f"Truncating table {table}")
                async with connection.cursor() as cursor:
                    await cursor.execute(
                        f'DELETE FROM "{table}";'
                    )
                    await connection.commit()
        finally:
            await connection.close()

    async def restore(self, backup_text: str, truncate: bool = False) -> None:
        rows_by_table = self._decode_backup(backup_text)
        connection = await get_postgres_connection()
        try:
            if truncate:
                await self._truncate_tables()

            generated_ids = {table: {} for table in TABLE_COLUMNS}
            for table in INSERT_ORDER:
                logger.info(f"Restoring table {table}")
                async with connection.cursor() as cursor:
                    for row in rows_by_table[table]:
                        old_id = row[TABLE_ID_COLUMNS[table]]
                        values = []
                        columns = []
                        for column in TABLE_COLUMNS[table]:
                            if column == TABLE_ID_COLUMNS[table]:
                                continue
                            value = row[column]
                            parent_table = FOREIGN_KEYS.get((table, column))
                            if parent_table is not None and value is not None:
                                value = generated_ids[parent_table][value]
                            columns.append(f'"{column}"')
                            values.append(value)

                        placeholders = ", ".join("%s" for _ in columns)
                        column_names = ", ".join(columns)
                        await cursor.execute(
                            f"INSERT INTO {TABLE_SQL_NAMES[table]} "
                            f"({column_names}) VALUES ({placeholders}) "
                            f'RETURNING "{TABLE_ID_COLUMNS[table]}";',
                            tuple(values),
                        )
                        generated_row = await cursor.fetchone()
                        if generated_row is None:
                            raise RuntimeError(
                                f"Insert into {table} did not return "
                                "a generated identifier"
                            )
                        generated_ids[table][old_id] = generated_row[0]
                    await connection.commit()
                logger.info("Restore complete")
        finally:
            await connection.close()

    @classmethod
    def _build_backup(cls, rows_by_table: dict[str, list[dict[str, Any]]]) -> dict:
        payload = {
            "studies": [],
            "patients": [],
            "researchers": rows_by_table["researcher"],
            "users": rows_by_table["user"],
            "api_keys": rows_by_table["api_key"],
        }
        for study in rows_by_table["study"]:
            study_record = dict(study)
            study_id = study["study_id"]
            for table, key in NESTED_TABLE_KEYS:
                study_record[key] = [
                    row for row in rows_by_table[table] if row["study_id"] == study_id
                ]
            payload["studies"].append(study_record)

        payload["patients"] = [
            row for row in rows_by_table["patient"] if row["study_id"] is None
        ]
        return payload

    @classmethod
    def _decode_backup(cls, backup_text: str) -> dict[str, list[dict[str, Any]]]:
        try:
            payload = json.loads(backup_text)
        except (json.JSONDecodeError, TypeError) as error:
            raise ValueError("Invalid backup JSON") from error

        expected_root_keys = {"studies", *ROOT_TABLE_KEYS.values()}
        if not isinstance(payload, dict) or set(payload) != expected_root_keys:
            raise ValueError("Invalid backup structure: unexpected root keys")
        for key in expected_root_keys:
            if not isinstance(payload[key], list):
                raise ValueError(f"Invalid backup structure: {key} must be a list")

        rows_by_table = {table: [] for table in TABLE_COLUMNS}
        study_keys = {key for _, key in NESTED_TABLE_KEYS}
        for study_payload in payload["studies"]:
            if not isinstance(study_payload, dict) or set(study_payload) != (
                set(TABLE_COLUMNS["study"]) | study_keys
            ):
                raise ValueError("Invalid backup structure for study record")
            study = cls._decode_record(
                "study",
                {column: study_payload[column] for column in TABLE_COLUMNS["study"]},
            )
            rows_by_table["study"].append(study)
            study_id = study["study_id"]
            for table, key in NESTED_TABLE_KEYS:
                nested_rows = study_payload[key]
                if not isinstance(nested_rows, list):
                    raise ValueError(f"Invalid backup structure: {key} must be a list")
                for nested_payload in nested_rows:
                    nested_row = cls._decode_record(table, nested_payload)
                    if nested_row["study_id"] != study_id:
                        raise ValueError(
                            f"Invalid backup reference: {table} study_id "
                            "does not match its parent"
                        )
                    rows_by_table[table].append(nested_row)

        for table, key in ROOT_TABLE_KEYS.items():
            for row_payload in payload[key]:
                row = cls._decode_record(table, row_payload)
                if table == "patient" and row["study_id"] is not None:
                    raise ValueError(
                        "Invalid backup structure: root patients must be unassigned"
                    )
                rows_by_table[table].append(row)

        cls._validate_identifiers_and_references(rows_by_table)
        return rows_by_table

    @classmethod
    def _decode_record(cls, table: str, record: Any) -> dict[str, Any]:
        if not isinstance(record, dict) or set(record) != set(TABLE_COLUMNS[table]):
            raise ValueError(f"Invalid backup record for {table} table")

        decoded = {}
        for column in TABLE_COLUMNS[table]:
            value = record[column]
            if (table, column) in DATE_COLUMNS and value is not None:
                try:
                    value = date.fromisoformat(value)
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Invalid backup date in {table}.{column}"
                    ) from error
            elif (table, column) in DATETIME_COLUMNS and value is not None:
                try:
                    value = datetime.fromisoformat(value)
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Invalid backup timestamp in {table}.{column}"
                    ) from error
            decoded[column] = value
        return decoded

    @classmethod
    def _validate_identifiers_and_references(
        cls, rows_by_table: dict[str, list[dict[str, Any]]]
    ) -> None:
        identifiers = {}
        for table, rows in rows_by_table.items():
            id_column = TABLE_ID_COLUMNS[table]
            identifiers[table] = set()
            for row in rows:
                identifier = row[id_column]
                if type(identifier) is not int or identifier <= 0:
                    raise ValueError(
                        f"Invalid backup identifier for {table}.{id_column}"
                    )
                if identifier in identifiers[table]:
                    raise ValueError(
                        f"Invalid backup: duplicate {table} identifier {identifier}"
                    )
                identifiers[table].add(identifier)

        for table, rows in rows_by_table.items():
            for row in rows:
                for column in TABLE_COLUMNS[table]:
                    parent_table = FOREIGN_KEYS.get((table, column))
                    if parent_table is None or row[column] is None:
                        continue
                    if (
                        type(row[column]) is not int
                        or row[column] not in identifiers[parent_table]
                    ):
                        raise ValueError(
                            f"Invalid backup reference: {table}.{column} "
                            f"{row[column]} does not exist in {parent_table}"
                        )

    @staticmethod
    def _json_default(value: Any) -> str:
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


__all__ = ["BackupService"]
