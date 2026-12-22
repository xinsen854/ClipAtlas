import sqlite3
from pathlib import Path
from uuid import UUID

from finecut.models import TimelineDocument


class TimelineVersionConflictError(RuntimeError):
    """The stored timeline moved on since the caller loaded it."""

    def __init__(self, *, expected_version: int, stored_version: int) -> None:
        super().__init__(
            f"timeline version conflict: based on {expected_version}, "
            f"stored is {stored_version}"
        )
        self.expected_version = expected_version
        self.stored_version = stored_version


class TimelineStore:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path.expanduser().resolve()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS timeline_documents (
                    project_id TEXT NOT NULL,
                    source_plan_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (project_id, source_plan_id)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def save(self, document: TimelineDocument) -> TimelineDocument:
        """Save with optimistic locking; returns the stored document.

        ``document.version`` is the version the caller loaded. If another
        window saved in between, the stored version differs and the save is
        rejected instead of silently overwriting that work. A successful
        save stores ``version + 1`` so the next save must base on it.
        """
        saved = document.model_copy(update={"version": document.version + 1})
        with self._connect() as connection:
            # BEGIN IMMEDIATE takes the write lock up front so the version
            # check and the write cannot interleave with another saver.
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT payload_json FROM timeline_documents
                WHERE project_id = ? AND source_plan_id = ?
                """,
                (str(document.project_id), str(document.source_plan_id)),
            ).fetchone()
            if row is not None:
                stored = TimelineDocument.model_validate_json(row[0])
                if stored.version != document.version:
                    raise TimelineVersionConflictError(
                        expected_version=document.version,
                        stored_version=stored.version,
                    )
            connection.execute(
                """
                INSERT INTO timeline_documents (project_id, source_plan_id, payload_json)
                VALUES (?, ?, ?)
                ON CONFLICT(project_id, source_plan_id) DO UPDATE SET
                    payload_json = excluded.payload_json
                """,
                (
                    str(saved.project_id),
                    str(saved.source_plan_id),
                    saved.model_dump_json(),
                ),
            )
        return saved

    def get(self, project_id: UUID, source_plan_id: UUID) -> TimelineDocument | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT payload_json FROM timeline_documents
                WHERE project_id = ? AND source_plan_id = ?
                """,
                (str(project_id), str(source_plan_id)),
            ).fetchone()
        return TimelineDocument.model_validate_json(row[0]) if row is not None else None
