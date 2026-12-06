"""LeadLoop: sales follow-up tracker for small service businesses."""

from __future__ import annotations

import base64
import os
import secrets
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Iterator, Literal
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Column, Float, Integer, MetaData, String, Table, create_engine, inspect, text
from sqlalchemy.engine import Engine

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("LEADLOOP_DB_PATH", str(BASE_DIR / "leadloop.db")))
LeadStage = Literal["New", "Contacted", "Quotation Sent", "Negotiation", "Won", "Lost"]
LeadSource = Literal["WhatsApp", "Instagram", "Facebook", "Referral", "Website", "Other"]

metadata = MetaData()
Table(
    "leads", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(120), nullable=False),
    Column("phone", String(40), nullable=False),
    Column("business", String(160), nullable=False, server_default=""),
    Column("source", String(30), nullable=False, server_default="WhatsApp"),
    Column("value", Float, nullable=False, server_default="0"),
    Column("stage", String(30), nullable=False, server_default="New"),
    Column("next_follow_up", String(10), nullable=False, server_default=""),
    Column("notes", String(2000), nullable=False, server_default=""),
    Column("created_at", String(40), nullable=False, server_default=text("CAST(CURRENT_TIMESTAMP AS VARCHAR)")),
    Column("updated_at", String(40), nullable=False, server_default=text("CAST(CURRENT_TIMESTAMP AS VARCHAR)")),
)
_engines: dict[str, Engine] = {}


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url or f"sqlite:///{DB_PATH.as_posix()}"


def get_engine() -> Engine:
    url = get_database_url()
    if url not in _engines:
        options = {"pool_pre_ping": True}
        if url.startswith("sqlite:"):
            options["connect_args"] = {"check_same_thread": False, "timeout": 10}
        _engines[url] = create_engine(url, **options)
    return _engines[url]


@contextmanager
def connect() -> Iterator:
    with get_engine().begin() as connection:
        yield connection


def init_db() -> None:
    if not os.getenv("DATABASE_URL"):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    metadata.create_all(engine)
    columns = {column["name"] for column in inspect(engine).get_columns("leads")}
    if "updated_at" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE leads ADD COLUMN updated_at VARCHAR(40) NOT NULL DEFAULT ''"))
            connection.execute(text("UPDATE leads SET updated_at = created_at WHERE updated_at = ''"))


class LeadFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=3, max_length=40)
    business: str = Field(default="", max_length=160)
    source: LeadSource = "WhatsApp"
    value: float = Field(default=0, ge=0, le=1_000_000_000_000)
    stage: LeadStage = "New"
    next_follow_up: str = Field(default="", max_length=10)
    notes: str = Field(default="", max_length=2000)

    @field_validator("next_follow_up")
    @classmethod
    def valid_date(cls, value: str) -> str:
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Follow-up date must use YYYY-MM-DD format") from exc
        return value


class LeadCreate(LeadFields):
    pass


class LeadUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, min_length=3, max_length=40)
    business: str | None = Field(default=None, max_length=160)
    source: LeadSource | None = None
    value: float | None = Field(default=None, ge=0, le=1_000_000_000_000)
    stage: LeadStage | None = None
    next_follow_up: str | None = Field(default=None, max_length=10)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("next_follow_up")
    @classmethod
    def valid_date(cls, value: str | None) -> str | None:
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Follow-up date must use YYYY-MM-DD format") from exc
        return "" if value == "" else value


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("RENDER") and not os.getenv("DATABASE_URL"):
        raise RuntimeError("Set DATABASE_URL to your Neon PostgreSQL connection string.")
    if os.getenv("RENDER") and not os.getenv("APP_ACCESS_PASSWORD"):
        raise RuntimeError("Set APP_ACCESS_PASSWORD before deploying the LeadLoop pilot.")
    init_db()
    yield


app = FastAPI(
    title="LeadLoop API",
    description="Sales pipeline and follow-up tracker for small businesses.",
    version="0.3.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def protect_pilot(request: Request, call_next):
    password = os.getenv("APP_ACCESS_PASSWORD")
    if not password or request.url.path == "/api/health":
        return await call_next(request)
    try:
        scheme, encoded = request.headers.get("authorization", "").split(" ", 1)
        if scheme.lower() != "basic":
            raise ValueError("Unsupported authentication")
        username, supplied = base64.b64decode(encoded, validate=True).decode("utf-8").split(":", 1)
    except (ValueError, UnicodeDecodeError):
        username, supplied = "", ""
    valid_user = secrets.compare_digest(username, os.getenv("APP_ACCESS_USERNAME", "leadloop"))
    valid_password = secrets.compare_digest(supplied, password)
    if not (valid_user and valid_password):
        return JSONResponse(
            status_code=401,
            content={"detail": "Authentication required"},
            headers={"WWW-Authenticate": 'Basic realm="LeadLoop pilot"'},
        )
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "LeadLoop", "version": "0.3.0"}


@app.get("/api/leads")
def list_leads(stage: LeadStage | None = Query(default=None)):
    query = "SELECT * FROM leads"
    params = {}
    if stage:
        query += " WHERE stage = :stage"
        params["stage"] = stage
    query += " ORDER BY created_at DESC, id DESC"
    with connect() as connection:
        rows = connection.execute(text(query), params).mappings().all()
        return [dict(row) for row in rows]


@app.post("/api/leads", status_code=201)
def create_lead(lead: LeadCreate):
    with connect() as connection:
        lead_id = connection.execute(text("""
            INSERT INTO leads (name, phone, business, source, value, stage, next_follow_up, notes)
            VALUES (:name, :phone, :business, :source, :value, :stage, :next_follow_up, :notes)
            RETURNING id
        """), lead.model_dump()).scalar_one()
        row = connection.execute(
            text("SELECT * FROM leads WHERE id = :id"), {"id": lead_id}
        ).mappings().one()
        return dict(row)


@app.patch("/api/leads/{lead_id}")
def update_lead(lead_id: int, update: LeadUpdate):
    changes = {
        key: value for key, value in update.model_dump(exclude_unset=True).items()
        if value is not None
    }
    if not changes:
        raise HTTPException(status_code=400, detail="No valid fields supplied")
    assignments = ", ".join(f"{field} = :{field}" for field in changes)
    changes["lead_id"] = lead_id
    with connect() as connection:
        result = connection.execute(text(
            f"UPDATE leads SET {assignments}, updated_at = CAST(CURRENT_TIMESTAMP AS VARCHAR) WHERE id = :lead_id"
        ), changes)
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Lead not found")
        row = connection.execute(
            text("SELECT * FROM leads WHERE id = :id"), {"id": lead_id}
        ).mappings().one()
        return dict(row)


@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: int):
    with connect() as connection:
        result = connection.execute(text("DELETE FROM leads WHERE id = :id"), {"id": lead_id})
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Lead not found")
    return {"deleted": True, "id": lead_id}


@app.get("/api/dashboard")
def dashboard():
    today = datetime.now(ZoneInfo("Africa/Kampala")).date().isoformat()
    with connect() as connection:
        def scalar(sql, params=None):
            return connection.execute(text(sql), params or {}).scalar_one()

        total = scalar("SELECT COUNT(*) FROM leads")
        won = scalar("SELECT COUNT(*) FROM leads WHERE stage = 'Won'")
        lost = scalar("SELECT COUNT(*) FROM leads WHERE stage = 'Lost'")
        active = scalar("SELECT COUNT(*) FROM leads WHERE stage NOT IN ('Won', 'Lost')")
        pipeline = scalar("SELECT COALESCE(SUM(value), 0) FROM leads WHERE stage NOT IN ('Won', 'Lost')")
        won_value = scalar("SELECT COALESCE(SUM(value), 0) FROM leads WHERE stage = 'Won'")
        overdue = scalar(
            "SELECT COUNT(*) FROM leads WHERE next_follow_up <> '' AND next_follow_up < :today AND stage NOT IN ('Won', 'Lost')",
            {"today": today},
        )
        due_today = scalar(
            "SELECT COUNT(*) FROM leads WHERE next_follow_up = :today AND stage NOT IN ('Won', 'Lost')",
            {"today": today},
        )
    return {
        "total_leads": total,
        "active_leads": active,
        "won_leads": won,
        "lost_leads": lost,
        "pipeline_value": pipeline,
        "won_value": won_value,
        "overdue_follow_ups": overdue,
        "follow_ups_today": due_today,
        "conversion_rate": round(won / total * 100, 1) if total else 0,
    }


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")
