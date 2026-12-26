"""The addresses (endpoints) that the API answers."""

from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request, Response
from sqlalchemy import Engine

from app import connections, query_service, suggestion_service
from app.api_models import (
    ConnectionRequest, ConnectionResponse, DatabaseSchema, HealthResponse, QueryRequest, QueryResponse, SqlRequest,
    SuggestionsResponse, TableInfo, UploadResponse,
)
from app.config import Settings, get_settings
from app.connections import ConnectedDatabase, get_connection_store
from app.data_source import DataSource, PostgresSource
from app.database import check_connection, get_engine
from app.file_reader import MAX_FILE_BYTES
from app.llm_client import LLMClient, get_llm_client
from app.rate_limiter import RateLimiter, get_rate_limiter
from app.temporary_store import TemporaryStore
from app.uploads import UploadStore, get_upload_store


def forbid_caching(response: Response) -> None:
    """Answers can contain private data, so no server in between may keep a copy."""
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/api", dependencies=[Depends(forbid_caching)])

# FastAPI calls get_engine() and passes the result to each endpoint.
EngineDependency = Annotated[Engine, Depends(get_engine)]
LLMDependency = Annotated[LLMClient, Depends(get_llm_client)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]
RateLimiterDependency = Annotated[RateLimiter, Depends(get_rate_limiter)]
UploadStoreDependency = Annotated[UploadStore, Depends(get_upload_store)]
ConnectionStoreDependency = Annotated[
    TemporaryStore[ConnectedDatabase], Depends(get_connection_store)
]

# Opens the visitor's own file or database. The key is sent in a header, because addresses are often written to log files.
UploadKey = Annotated[str | None, Header(alias="X-Upload-Key", max_length=100)]

# Only simple lowercase names are accepted. Anything else gets a 422 error.
TableName = Annotated[str, Path(pattern=r"^[a-z_][a-z0-9_]*$", max_length=63)]


def get_data_source(
    engine: EngineDependency,
    uploads: UploadStoreDependency,
    databases: ConnectionStoreDependency,
    key: UploadKey = None,
) -> DataSource:
    """The visitor's own data if they send its key, otherwise the sample store."""
    if not key:
        return PostgresSource(engine)
    return databases.get(key) if key.startswith(connections.KEY_PREFIX) else uploads.get(key)


SourceDependency = Annotated[DataSource, Depends(get_data_source)]


def get_visitor(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit_questions(request: Request, limiter: RateLimiterDependency) -> None:
    """Stop one visitor from using up the free AI quota."""
    wait_seconds = limiter.check(get_visitor(request))
    if wait_seconds:
        raise HTTPException(
            status_code=429,
            detail=f"Too many questions. Please wait {wait_seconds} seconds.",
            headers={"Retry-After": str(wait_seconds)},
        )


@router.get("/live")
def live(
    uploads: UploadStoreDependency, databases: ConnectionStoreDependency
) -> dict[str, str]:
    """Check only that the server is running.

    The host calls this often. It must not touch the database, because that would
    keep the free database awake and use up its monthly hours. It is a good moment
    to forget old files and passwords.
    """
    uploads.remove_expired()
    databases.remove_expired()
    return {"status": "ok"}


@router.get("/health")
def health(engine: EngineDependency) -> HealthResponse:
    """Check that the server is running and can reach the database."""
    check_connection(engine)
    return HealthResponse(status="ok", database="connected")


@router.get("/schema")
def read_schema(source: SourceDependency) -> DatabaseSchema:
    """Return every table with its columns and relationships."""
    return source.get_schema()


@router.get("/schema/{table_name}")
def read_table(table_name: TableName, source: SourceDependency) -> TableInfo:
    """Return one table with its columns and relationships."""
    tables = source.get_schema().tables
    table = next((table for table in tables if table.name == table_name), None)
    if table is None:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' was not found.")
    return table


@router.post("/query", dependencies=[Depends(limit_questions)])
def ask_question(
    request: QueryRequest,
    source: SourceDependency,
    llm: LLMDependency,
    settings: SettingsDependency,
) -> QueryResponse:
    """Turn an English question into SQL, run it safely and explain the result."""
    return query_service.answer_question(
        request.question, source, llm, settings, request.previous
    )


@router.post("/sql", dependencies=[Depends(limit_questions)])
def run_sql(
    request: SqlRequest, source: SourceDependency, settings: SettingsDependency
) -> QueryResponse:
    """Run edited or saved SQL. It is validated in the same way, and uses no AI."""
    return query_service.run_user_sql(request.question, request.sql, source, settings)


@router.post("/suggestions", dependencies=[Depends(limit_questions)])
def suggest_questions(source: SourceDependency, llm: LLMDependency) -> SuggestionsResponse:
    """Ask the AI for questions that suit this database."""
    return SuggestionsResponse(questions=suggestion_service.suggest_questions(source.get_schema(), llm))


async def read_file_body(request: Request) -> bytes:
    """Read the file piece by piece, and stop as soon as it is too large.

    The size that the browser announces is not trusted: it could be a lie.
    """
    content = bytearray()
    async for piece in request.stream():
        content += piece
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413, detail="The file is too large. The limit is 4 MB."
            )
    return bytes(content)


@router.post("/uploads", dependencies=[Depends(limit_questions)], status_code=201)
def upload_file(
    request: Request,
    content: Annotated[bytes, Depends(read_file_body)],
    file_name: Annotated[str, Header(alias="X-File-Name", max_length=1000)],
    uploads: UploadStoreDependency,
    settings: SettingsDependency,
) -> UploadResponse:
    """Store a CSV or Excel file for a short time and return its secret key."""
    name = unquote(file_name)  # Headers only allow simple characters.
    key, upload = uploads.add(
        name, content, get_visitor(request), list_values=settings.share_results_with_llm
    )
    return UploadResponse(
        key=key, file_name=name, uses_rupees=upload.uses_rupees, tables=upload.schema.tables
    )


@router.delete("/uploads", status_code=204)
def delete_upload(uploads: UploadStoreDependency, key: UploadKey = None) -> None:
    """Delete the file now, instead of waiting until it expires."""
    if key:
        uploads.delete(key)


@router.post("/connections", dependencies=[Depends(limit_questions)], status_code=201)
def connect_database(
    request: Request,
    body: ConnectionRequest,
    databases: ConnectionStoreDependency,
    settings: SettingsDependency,
) -> ConnectionResponse:
    """Connect to the visitor's own PostgreSQL database and return a secret key."""
    visitor = get_visitor(request)
    databases.check_space(visitor)
    address = connections.parse_address(body.address.get_secret_value())
    database = connections.open_database(address, settings.allow_private_databases)
    return ConnectionResponse(
        key=databases.add(database, visitor),
        database_name=database.name,
        uses_rupees=database.uses_rupees,
        tables=database.schema.tables,
    )


@router.delete("/connections", status_code=204)
def disconnect_database(databases: ConnectionStoreDependency, key: UploadKey = None) -> None:
    """Forget the password now, instead of waiting until it expires."""
    if key:
        databases.delete(key)
