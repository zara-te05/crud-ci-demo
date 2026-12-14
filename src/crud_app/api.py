"""API REST del CRUD de tareas con FastAPI.

Local:   uvicorn crud_app.api:app --reload
EC2:     crud-api   (lee HOST, PORT y CRUD_DB_PATH del entorno)
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from crud_app import __version__
from crud_app.repository import TaskNotFoundError, TaskRepository


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200, examples=["Comprar pan"])


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    done: bool


def create_app(db_path: str | None = None) -> FastAPI:
    db_path = db_path or os.getenv("CRUD_DB_PATH", "tasks.db")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.repo = TaskRepository(db_path)
        yield
        app.state.repo.close()

    app = FastAPI(title="crud-ci-demo", version=__version__, lifespan=lifespan)

    def repo(request: Request) -> TaskRepository:
        return request.app.state.repo

    @app.exception_handler(TaskNotFoundError)
    async def not_found(_: Request, exc: TaskNotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def bad_value(_: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.get("/health", tags=["ops"])
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.get("/tasks", response_model=list[TaskOut], tags=["tasks"])
    def list_tasks(request: Request):
        return [t.__dict__ for t in repo(request).list()]

    @app.post(
        "/tasks",
        response_model=TaskOut,
        status_code=status.HTTP_201_CREATED,
        tags=["tasks"],
    )
    def create_task(body: TaskIn, request: Request):
        return repo(request).create(body.title).__dict__

    @app.get("/tasks/{task_id}", response_model=TaskOut, tags=["tasks"])
    def get_task(task_id: int, request: Request):
        return repo(request).get(task_id).__dict__

    @app.patch("/tasks/{task_id}", response_model=TaskOut, tags=["tasks"])
    def update_task(task_id: int, body: TaskPatch, request: Request):
        return repo(request).update(task_id, body.title, body.done).__dict__

    @app.delete(
        "/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["tasks"]
    )
    def delete_task(task_id: int, request: Request):
        repo(request).delete(task_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return app


app = create_app()


def run() -> None:
    """Punto de entrada `crud-api` (lo usa el servicio systemd en EC2)."""
    import uvicorn

    uvicorn.run(
        "crud_app.api:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        workers=1,  # SQLite: un solo proceso escritor
    )
