# Database Backup and Restore

`BackupService` exports the PostgreSQL application data as a JSON string and can restore that string into the configured database.

```python
from src.services.backup import BackupService

service = BackupService()
backup_text = await service.backup()
await service.restore(backup_text, truncate=True)
```

`backup()` reads all ten application tables from one repeatable-read, read-only transaction. `restore(backup_text)` adds the backed-up records to the current database. Pass `truncate=True` to clear all ten application tables and restart their identity sequences before inserting the backup. Truncation and inserts run in one transaction, so an invalid record, uniqueness conflict, or database error rolls back the entire restore, including the truncation.

## JSON structure

The document contains these root arrays:

- `studies`: study rows, each with nested `patients`, `study_researchers`, `visits`, `adverse_events`, `monitoring`, and `protocols` arrays.
- `patients`: patients not assigned to a study (`study_id` is `null`).
- `researchers`, `users`, and `api_keys`: their respective table rows.

Each entity is serialized with its table columns, including its original primary key and foreign-key values. Date and timestamp values use ISO 8601 strings. A visit or adverse event keeps both its study and patient references; those references are independent and can point to different studies.

On restore, primary-key fields from the JSON are used only as mapping keys and are not inserted. PostgreSQL generates new identifiers, and the service translates every foreign key through the generated IDs for the corresponding table. Unique values such as study names, patient numbers, user names, and API-key hashes are not merged; a conflict makes PostgreSQL reject and roll back the restore.

## Sensitive data

Backups include patient and study information, user password hashes, and API-key hashes. Store backup files as sensitive data, restrict access and retention, and transfer them only through protected channels. The JSON is not encrypted by `BackupService`.

## Initialization safety

The normal database initializer creates the API-key table without dropping it, so opening an application connection does not erase existing keys. Backup and restore use a raw connection helper to avoid running initialization as a side effect of a data operation.
