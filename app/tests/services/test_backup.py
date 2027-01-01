import json
from datetime import date, datetime
from unittest.mock import AsyncMock, patch

import pytest
from src.services import backup as backup_module
from src.services.backup import BackupService

TEST_TIMESTAMP = datetime(2026, 1, 2, 3, 4, 5)
TEST_DATE = date(2026, 1, 3)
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
INSERT_ID_START = 1000
FAILURE_TABLE = "adverse_event"


def make_rows():
    common_audit = {
        "created_at": TEST_TIMESTAMP,
        "created_by": "test-user",
        "updated_at": TEST_TIMESTAMP,
        "updated_by": "test-user",
    }
    return {
        "user": [
            {
                "user_id": 1,
                "user_name": "researcher-user",
                "pass_hash": "password-hash",
                "user_role": "researcher",
                "change_pass": False,
                **common_audit,
            }
        ],
        "api_key": [
            {
                "api_key_id": 2,
                "user_name": "researcher-user",
                "api_key_hash": "api-key-hash",
                "key_name": "test-key",
                "key_description": "backup test key",
                "valid_until": TEST_DATE,
                "created_at": TEST_TIMESTAMP,
                "created_by": "test-user",
                "updated_at": TEST_TIMESTAMP,
                "updated_by": "test-user",
            }
        ],
        "study": [
            {
                "study_id": 10,
                "protocol": "protocol-10",
                "name": "study-10",
                "sponsor": "sponsor",
                "start_date": None,
                "end_date": None,
                "protocol_visits": 1,
                "comments": None,
                **common_audit,
            },
            {
                "study_id": 11,
                "protocol": "protocol-11",
                "name": "study-11",
                "sponsor": "sponsor",
                "start_date": TEST_DATE,
                "end_date": None,
                "protocol_visits": 1,
                "comments": None,
                **common_audit,
            },
        ],
        "patient": [
            {
                "patient_id": 20,
                "study_id": 10,
                "number": "patient-20",
                "name": "patient one",
                "start_date": TEST_DATE,
                "exit_date": None,
                "status": "active",
                "comments": None,
                **common_audit,
            },
            {
                "patient_id": 21,
                "study_id": 11,
                "number": "patient-21",
                "name": "patient two",
                "start_date": TEST_DATE,
                "exit_date": None,
                "status": "active",
                "comments": None,
                **common_audit,
            },
            {
                "patient_id": 22,
                "study_id": None,
                "number": "patient-22",
                "name": "unassigned patient",
                "start_date": TEST_DATE,
                "exit_date": None,
                "status": "screening",
                "comments": None,
                **common_audit,
            },
        ],
        "researcher": [
            {
                "researcher_id": 30,
                "number": "researcher-30",
                "name": "Researcher",
                "phone": None,
                "email": None,
                "comments": None,
                **common_audit,
            }
        ],
        "study_researcher": [
            {
                "sr_id": 40,
                "study_id": 10,
                "researcher_id": 30,
                "role": "principal investigator",
                "study_comments": None,
                **common_audit,
            }
        ],
        "adverse_event": [
            {
                "adverse_event_id": 50,
                "study_id": 11,
                "patient_id": 20,
                "event_date": TEST_DATE,
                "event_type": "event",
                "description": "patient from another study",
                "comments": None,
                **common_audit,
            }
        ],
        "monitoring": [
            {
                "monitoring_id": 60,
                "study_id": 10,
                "meeting_date": TEST_DATE,
                "monitor": "monitor",
                "comments": None,
                **common_audit,
            }
        ],
        "protocol": [
            {
                "protocol_id": 70,
                "study_id": 11,
                "title": "milestone",
                "event_date": TEST_TIMESTAMP,
                "description": None,
                **common_audit,
            }
        ],
        "visit": [
            {
                "visit_id": 80,
                "study_id": 10,
                "patient_id": 21,
                "visit_date": TEST_DATE,
                "visit_type": "follow-up",
                "comments": None,
                **common_audit,
            }
        ],
    }


class AsyncContext:
    def __init__(self, value, connection=None):
        self.value = value
        self.connection = connection

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, exc_type, exc_value, traceback):
        if self.connection is not None:
            self.connection.rolled_back = exc_type is not None
            self.connection.committed = exc_type is None
        return False


class RecordingCursor:
    def __init__(self, rows, fail_on_table=None):
        self.rows = rows
        self.fail_on_table = fail_on_table
        self.executed = []
        self.result = None
        self.insert_count = 0
        self.inserted_records = []

    async def execute(self, query, params=None):
        self.executed.append((query, params))
        if query.startswith("SELECT"):
            table = query.split("FROM public.", maxsplit=1)[1].split()[0]
            table = table.strip('"')
            self.result = self.rows[table]
            return
        if query.startswith("INSERT"):
            table = query.split("INTO public.", maxsplit=1)[1].split()[0]
            table = table.strip('"')
            if table == self.fail_on_table:
                raise RuntimeError("insert failed")
            self.insert_count += 1
            self.result = (INSERT_ID_START + self.insert_count,)
            columns = query.split("(", maxsplit=1)[1].split(")", maxsplit=1)[0]
            column_names = [column.strip().strip('"') for column in columns.split(",")]
            self.inserted_records.append(
                (table, dict(zip(column_names, params, strict=True)), self.result[0])
            )

    async def fetchall(self):
        return self.result

    async def fetchone(self):
        return self.result


class RecordingConnection:
    def __init__(self, rows, fail_on_table=None):
        self.cursor_instance = RecordingCursor(rows, fail_on_table)
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def transaction(self):
        return AsyncContext(self, self)

    def cursor(self, **kwargs):
        return AsyncContext(self.cursor_instance)

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_backup_and_restore_preserve_data_and_remap_all_identifiers():
    source = RecordingConnection(make_rows())
    target = RecordingConnection({table: [] for table in TABLE_ID_COLUMNS})
    connection_factory = AsyncMock(side_effect=[source, target])
    service = BackupService()

    with patch.object(backup_module, "get_postgres_connection", connection_factory):
        backup_text = await service.backup()
        await service.restore(backup_text)

    backup = json.loads(backup_text)
    assert backup["studies"][0]["study_id"] == 10
    assert backup["studies"][0]["patients"][0]["patient_id"] == 20
    assert backup["patients"][0]["patient_id"] == 22
    assert backup["studies"][1]["adverse_events"][0]["patient_id"] == 20
    assert backup["studies"][0]["visits"][0]["patient_id"] == 21
    assert backup["studies"][0]["start_date"] is None
    assert backup["api_keys"][0]["valid_until"] == TEST_DATE.isoformat()
    assert backup["studies"][0]["created_at"] == TEST_TIMESTAMP.isoformat()

    inserts = [
        (query, params)
        for query, params in target.cursor_instance.executed
        if query.startswith("INSERT")
    ]
    inserted_tables = [
        query.split("INTO public.", maxsplit=1)[1].split()[0].strip('"')
        for query, _ in inserts
    ]
    assert set(inserted_tables) == set(TABLE_ID_COLUMNS)

    for query, _params in inserts:
        table = query.split("INTO public.", maxsplit=1)[1].split()[0].strip('"')
        id_column = TABLE_ID_COLUMNS[table]
        inserted_columns = query.split("(", maxsplit=1)[1].split(")", maxsplit=1)[0]
        assert id_column not in inserted_columns

    new_study_ids = {
        record["name"]: generated_id
        for table, record, generated_id in target.cursor_instance.inserted_records
        if table == "study"
    }
    new_patient_ids = {
        record["number"]: generated_id
        for table, record, generated_id in target.cursor_instance.inserted_records
        if table == "patient"
    }
    new_researcher_ids = {
        record["number"]: generated_id
        for table, record, generated_id in target.cursor_instance.inserted_records
        if table == "researcher"
    }
    study_researcher = next(
        record
        for table, record, _ in target.cursor_instance.inserted_records
        if table == "study_researcher"
    )
    adverse_event = next(
        record
        for table, record, _ in target.cursor_instance.inserted_records
        if table == "adverse_event"
    )
    visit = next(
        record
        for table, record, _ in target.cursor_instance.inserted_records
        if table == "visit"
    )
    assert study_researcher["study_id"] == new_study_ids["study-10"]
    assert study_researcher["researcher_id"] == new_researcher_ids["researcher-30"]
    assert adverse_event["study_id"] == new_study_ids["study-11"]
    assert adverse_event["patient_id"] == new_patient_ids["patient-20"]
    assert visit["study_id"] == new_study_ids["study-10"]
    assert visit["patient_id"] == new_patient_ids["patient-21"]

    assert source.closed
    assert target.closed
    assert source.committed
    assert target.committed
    assert len(new_study_ids) == 2


@pytest.mark.asyncio
async def test_restore_truncates_all_tables_before_inserting():
    source = RecordingConnection(make_rows())
    target = RecordingConnection({table: [] for table in TABLE_ID_COLUMNS})
    service = BackupService()
    connection_factory = AsyncMock(side_effect=[source, target])

    with patch.object(backup_module, "get_postgres_connection", connection_factory):
        backup_text = await service.backup()
        await service.restore(backup_text, truncate=True)

    target_queries = [query for query, _ in target.cursor_instance.executed]
    truncate_query = next(
        query for query in target_queries if query.startswith("TRUNCATE")
    )
    assert "RESTART IDENTITY" in truncate_query
    assert all(
        f'"{table}"' in truncate_query or f".{table}" in truncate_query
        for table in TABLE_ID_COLUMNS
    )
    assert target_queries.index(truncate_query) < next(
        index
        for index, query in enumerate(target_queries)
        if query.startswith("INSERT")
    )


@pytest.mark.asyncio
async def test_restore_rejects_broken_references_before_opening_connection():
    source = RecordingConnection(make_rows())
    connection_factory_for_backup = AsyncMock(return_value=source)
    connection_factory = AsyncMock()
    service = BackupService()
    with patch.object(
        backup_module, "get_postgres_connection", connection_factory_for_backup
    ):
        malformed = json.loads(await service.backup())
    malformed["studies"][0]["study_researchers"][0]["researcher_id"] = 9999

    with (
        patch.object(backup_module, "get_postgres_connection", connection_factory),
        pytest.raises(ValueError, match="reference"),
    ):
        await service.restore(json.dumps(malformed))

    connection_factory.assert_not_awaited()


@pytest.mark.asyncio
async def test_restore_rolls_back_and_closes_connection_when_insert_fails():
    source = RecordingConnection(make_rows())
    target = RecordingConnection(
        {table: [] for table in TABLE_ID_COLUMNS}, fail_on_table=FAILURE_TABLE
    )
    service = BackupService()
    connection_factory = AsyncMock(side_effect=[source, target])

    with (
        patch.object(backup_module, "get_postgres_connection", connection_factory),
        pytest.raises(RuntimeError, match="insert failed"),
    ):
        backup_text = await service.backup()
        await service.restore(backup_text, truncate=True)

    assert target.rolled_back
    assert not target.committed
    assert target.closed
    assert any(
        query.startswith("TRUNCATE") for query, _ in target.cursor_instance.executed
    )
