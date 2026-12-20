"""SQLite task store for M3-01."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


class TaskStore:
    """Small single-process SQLite store for task state and result references."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.db_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    sample_id TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    use_llm_report INTEGER NOT NULL,
                    llm_mode TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress INTEGER NOT NULL,
                    current_step TEXT NOT NULL,
                    message TEXT NOT NULL,
                    error_json TEXT,
                    generation_mode TEXT,
                    result_json TEXT,
                    output_dir TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)"
            )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        data = dict(row)
        data["use_llm_report"] = bool(data["use_llm_report"])
        data["request"] = json.loads(data["request_json"]) if data.get("request_json") else None
        data["error"] = json.loads(data["error_json"]) if data.get("error_json") else None
        data["result"] = json.loads(data["result_json"]) if data.get("result_json") else None
        return data

    def create_task(
        self,
        task_id: str,
        sample_id: str,
        model_id: str,
        use_llm_report: bool,
        llm_mode: str,
        request: Dict[str, Any],
        output_dir: str,
        created_at: str,
        updated_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        timestamp = updated_at or created_at
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO tasks (
                    task_id, sample_id, model_id, use_llm_report, llm_mode, request_json,
                    status, progress, current_step, message, error_json, generation_mode,
                    result_json, output_dir, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'queued', 0, 'queued', ?, NULL, NULL, NULL, ?, ?, ?)
                """,
                (
                    task_id,
                    sample_id,
                    model_id,
                    1 if use_llm_report else 0,
                    llm_mode,
                    json.dumps(request, ensure_ascii=False),
                    "任务已排队",
                    output_dir,
                    created_at,
                    timestamp,
                ),
            )
        task = self.get_task(task_id)
        if task is None:
            raise RuntimeError("Task insert failed: %s" % task_id)
        return task

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def list_tasks(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._connect() as connection:
            if status is None:
                rows = connection.execute(
                    "SELECT * FROM tasks ORDER BY created_at ASC"
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM tasks WHERE status = ? ORDER BY created_at ASC",
                    (status,),
                ).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def mark_running(
        self,
        task_id: str,
        progress: int,
        current_step: str,
        message: str,
        updated_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE tasks
                   SET status = 'running', progress = ?, current_step = ?, message = ?,
                       error_json = NULL, updated_at = ?
                 WHERE task_id = ?
                """,
                (int(progress), current_step, message, updated_at, task_id),
            )

    def update_progress(
        self,
        task_id: str,
        progress: int,
        current_step: str,
        message: str,
        updated_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE tasks
                   SET status = 'running', progress = ?, current_step = ?, message = ?, updated_at = ?
                 WHERE task_id = ?
                """,
                (int(progress), current_step, message, updated_at, task_id),
            )

    def mark_succeeded(
        self,
        task_id: str,
        generation_mode: str,
        result: Dict[str, Any],
        updated_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE tasks
                   SET status = 'succeeded', progress = 100, current_step = 'completed',
                       message = '任务完成', error_json = NULL, generation_mode = ?,
                       result_json = ?, updated_at = ?
                 WHERE task_id = ?
                """,
                (
                    generation_mode,
                    json.dumps(result, ensure_ascii=False),
                    updated_at,
                    task_id,
                ),
            )

    def mark_failed(
        self,
        task_id: str,
        error: Dict[str, Any],
        progress: int,
        current_step: str,
        message: str,
        updated_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE tasks
                   SET status = 'failed', progress = ?, current_step = ?, message = ?,
                       error_json = ?, updated_at = ?
                 WHERE task_id = ?
                """,
                (
                    int(progress),
                    current_step,
                    message,
                    json.dumps(error, ensure_ascii=False),
                    updated_at,
                    task_id,
                ),
            )