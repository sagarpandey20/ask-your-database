"""Starts the FastAPI application."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.routes import router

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
