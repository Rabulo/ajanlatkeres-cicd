"""Ajánlatkérés-kezelő: a HTTP-végpontok és a weboldal kiszolgálása."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, StringConstraints

from app import database
from app.rules import Status, can_change, can_delete

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    database.init()
    yield


app = FastAPI(title="Ajánlatkérés-kezelő", lifespan=lifespan)


class NewRequest(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    email: EmailStr
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)
    ]


class StatusChange(BaseModel):
    status: Status


class RequestOut(BaseModel):
    id: int
    name: str
    email: str
    description: str
    status: Status
    created_at: str


def find_or_404(request_id: int) -> dict:
    found = database.get(request_id)
    if found is None:
        raise HTTPException(404, "Nincs ilyen ajánlatkérés.")
    return found


@app.get("/health")
def health() -> dict[str, str]:
    """A deploy ebből látja, hogy az alkalmazás él, eléri az adatbázist, és melyik verzió fut."""
    database.list_all(Status.NEW)
    return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}


@app.post("/api/requests", status_code=201)
def create_request(data: NewRequest) -> RequestOut:
    return database.create(data.name, data.email, data.description)


@app.get("/api/requests")
def list_requests(status: Status | None = None) -> list[RequestOut]:
    return database.list_all(status)


@app.patch("/api/requests/{request_id}")
def change_status(request_id: int, change: StatusChange) -> RequestOut:
    current = Status(find_or_404(request_id)["status"])
    if not can_change(current, change.status):
        raise HTTPException(409, f"Nem megengedett állapotváltás: {current} → {change.status}.")
    if not database.set_status(request_id, current, change.status):
        raise HTTPException(409, "A kérés állapota közben megváltozott, frissítsd a listát.")
    return find_or_404(request_id)


@app.delete("/api/requests/{request_id}", status_code=204)
def delete_request(request_id: int) -> None:
    if not can_delete(Status(find_or_404(request_id)["status"])):
        raise HTTPException(409, "Csak lezárt ajánlatkérés törölhető.")
    database.delete(request_id)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
