"""Starts the FastAPI application."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.file_reader import FileError
from app.llm_client import LLMError
from app.query_service import QuestionError
from app.routes import router
from app.uploads import UploadLimitError, UploadMissingError

logger = logging.getLogger("uvicorn.error")

app = FastAPI(
    title="Ask Your Database",
    description="Ask questions about a database in plain English.",
    version="0.1.0",
)
app.include_router(router)


@app.exception_handler(OperationalError)
def handle_database_error(request: Request, error: OperationalError) -> JSONResponse:
    """Log the details for us, but show the user only a safe message."""
    logger.error("Database error on %s: %s", request.url.path, error)
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is not available. Please try again shortly."},
    )


@app.exception_handler(LLMError)
def handle_llm_error(request: Request, error: LLMError) -> JSONResponse:
    """The AI provider is slow, busy or misconfigured."""
    logger.error("LLM error: %r", error.__cause__ or error)
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(QuestionError)
def handle_question_error(request: Request, error: QuestionError) -> JSONResponse:
    """We understood the request, but could not answer this question."""
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(FileError)
def handle_file_error(request: Request, error: FileError) -> JSONResponse:
    """The uploaded file cannot be used."""
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(UploadLimitError)
def handle_upload_limit(request: Request, error: UploadLimitError) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": str(error)})


@app.exception_handler(UploadMissingError)
def handle_missing_upload(request: Request, error: UploadMissingError) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"detail": "Your file is no longer on the server. Please upload it again."},
    )
