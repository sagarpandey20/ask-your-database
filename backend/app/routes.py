"""The addresses (endpoints) that the API answers."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy import Engine

from app import query_service, schema_service, suggestion_service
from app.api_models import (
    DatabaseSchema, HealthResponse, QueryRequest, QueryResponse, SqlRequest,
    SuggestionsResponse, TableInfo,
)
from app.config import Settings, get_settings
from app.database import check_connection, get_engine
from app.llm_client import LLMClient, get_llm_client
from app.rate_limiter import RateLimiter, get_rate_limiter

router = APIRouter(prefix="/api")

# FastAPI calls get_engine() and passes the result to each endpoint.
EngineDependency = Annotated[Engine, Depends(get_engine)]
LLMDependency = Annotated[LLMClient, Depends(get_llm_client)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]
RateLimiterDependency = Annotated[RateLimiter, Depends(get_rate_limiter)]

# Only simple lowercase names are accepted. Anything else gets a 422 error.
TableName = Annotated[str, Path(pattern=r"^[a-z_][a-z0-9_]*$", max_length=63)]


def limit_questions(request: Request, limiter: RateLimiterDependency) -> None:
    """Stop one visitor from using up the free AI quota."""
    visitor = request.client.host if request.client else "unknown"
    wait_seconds = limiter.check(visitor)
    if wait_seconds:
        raise HTTPException(
            status_code=429,
            detail=f"Too many questions. Please wait {wait_seconds} seconds.",
            headers={"Retry-After": str(wait_seconds)},
        )


@router.get("/live")
def live() -> dict[str, str]:
    """Check only that the server is running.

    The host calls this often. It must not touch the database, because that would
    keep the free database awake and use up its monthly hours.
    """
    return {"status": "ok"}


@router.get("/health")
def health(engine: EngineDependency) -> HealthResponse:
    """Check that the server is running and can reach the database."""
    check_connection(engine)
    return HealthResponse(status="ok", database="connected")


@router.get("/schema")
def read_schema(engine: EngineDependency) -> DatabaseSchema:
    """Return every table with its columns and relationships."""
    return schema_service.get_database_schema(engine)


@router.get("/schema/{table_name}")
def read_table(table_name: TableName, engine: EngineDependency) -> TableInfo:
    """Return one table with its columns and relationships."""
    table = schema_service.get_table(engine, table_name)
    if table is None:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' was not found.")
    return table


@router.post("/query", dependencies=[Depends(limit_questions)])
def ask_question(
    request: QueryRequest,
    engine: EngineDependency,
    llm: LLMDependency,
    settings: SettingsDependency,
) -> QueryResponse:
    """Turn an English question into SQL, run it safely and explain the result."""
    return query_service.answer_question(
        request.question, engine, llm, settings, request.previous
    )


@router.post("/sql", dependencies=[Depends(limit_questions)])
def run_sql(
    request: SqlRequest, engine: EngineDependency, settings: SettingsDependency
) -> QueryResponse:
    """Run edited or saved SQL. It is validated in the same way, and uses no AI."""
    return query_service.run_user_sql(request.question, request.sql, engine, settings)


@router.post("/suggestions", dependencies=[Depends(limit_questions)])
def suggest_questions(engine: EngineDependency, llm: LLMDependency) -> SuggestionsResponse:
    """Ask the AI for questions that suit this database."""
    schema = schema_service.get_database_schema(engine)
    return SuggestionsResponse(questions=suggestion_service.suggest_questions(schema, llm))
