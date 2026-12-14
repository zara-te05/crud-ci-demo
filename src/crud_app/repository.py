"""Capa de acceso a datos: operaciones CRUD de tareas en SQLite."""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False


class TaskNotFoundError(LookupError):
    """Se lanza cuando una tarea no existe."""


class TaskRepository:
    def __init__(self, db_path: str = "tasks.db") -> None:
        # check_same_thread=False + lock: FastAPI atiende peticiones en varios hilos.
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.lock = threading.RLock()
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT    NOT NULL,
                done  INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self.conn.commit()

    # --- Create ---
    def create(self, title: str) -> Task:
        title = self._validate_title(title)
        with self.lock:
            cur = self.conn.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            self.conn.commit()
        return Task(id=cur.lastrowid, title=title, done=False)

    # --- Read ---
    def get(self, task_id: int) -> Task:
        with self.lock:
            row = self.conn.execute(
                "SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        if row is None:
            raise TaskNotFoundError(f"La tarea {task_id} no existe")
        return Task(id=row[0], title=row[1], done=bool(row[2]))

    def list(self) -> list[Task]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, title, done FROM tasks ORDER BY id"
            ).fetchall()
        return [Task(id=r[0], title=r[1], done=bool(r[2])) for r in rows]

    # --- Update ---
    def update(
        self, task_id: int, title: str | None = None, done: bool | None = None
    ) -> Task:
        with self.lock:
            task = self.get(task_id)
            if title is not None:
                task.title = self._validate_title(title)
            if done is not None:
                task.done = done
            self.conn.execute(
                "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
                (task.title, int(task.done), task.id),
            )
            self.conn.commit()
        return task

    # --- Delete ---
    def delete(self, task_id: int) -> None:
        with self.lock:
            cur = self.conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            self.conn.commit()
        if cur.rowcount == 0:
            raise TaskNotFoundError(f"La tarea {task_id} no existe")

    def close(self) -> None:
        with self.lock:
            self.conn.close()

    @staticmethod
    def _validate_title(title: str) -> str:
        title = (title or "").strip()
        if not title:
            raise ValueError("El título no puede estar vacío")
        return title
