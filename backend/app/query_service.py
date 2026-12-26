"""The heart of the project: question -> SQL -> validation -> result -> explanation."""

import logging
import time

from app import prompts
from app.api_models import PreviousQuery, QueryResponse
from app.config import Settings
from app.data_source import DataSource
from app.llm_client import LLMClient, LLMError, remove_code_block
from app.query_runner import QueryFailedError, QueryResult, QueryTimeoutError
from app.sql_validator import UnsafeQueryError, validate_sql

logger = logging.getLogger("uvicorn.error")

# The first try plus one correction. A limit stops endless, costly AI calls.
MAX_ATTEMPTS = 2

TOO_SLOW = "This took too long to answer. Try a shorter time period."


class QuestionError(Exception):
    """The question could not be answered. The message is safe to show to the user."""


def answer_question(
    question: str,
    source: DataSource,
    llm: LLMClient,
    settings: Settings,
    previous: PreviousQuery | None = None,
) -> QueryResponse:
    started = time.perf_counter()
    schema = source.get_schema()
    allowed_tables = {table.name for table in schema.tables}
    instructions = prompts.build_sql_instructions(schema, source.dialect)
    question_message = prompts.build_question_message(question, previous)
    message = question_message

    for attempt in range(1, MAX_ATTEMPTS + 1):
        reply = remove_code_block(llm.complete(instructions, message))

        if reply.upper().startswith(prompts.CANNOT_ANSWER):
            reason = reply[len(prompts.CANNOT_ANSWER):].strip()
            raise QuestionError(reason or "This database cannot answer that question.")

        try:
            # Every attempt is validated. A corrected query gets no special trust.
            sql = validate_sql(reply, allowed_tables, source.dialect)
            result = source.run(sql, settings.max_rows)
        except (UnsafeQueryError, QueryFailedError) as error:
            logger.warning("Attempt %d failed: %s", attempt, error)
            message = prompts.build_correction_message(question_message, reply, str(error))
            continue
        except QueryTimeoutError as error:
            raise QuestionError(TOO_SLOW) from error

        explanation = _explain(question_message, result, source, llm, settings)
        return _build_response(question, sql, result, explanation, started, attempt)

    raise QuestionError(
        "I could not create a safe, working query for that. Try asking it differently."
    )


def run_user_sql(
    question: str, sql: str, source: DataSource, settings: Settings
) -> QueryResponse:
    """Run SQL written by a person. It passes the same checks as the AI's SQL."""
    started = time.perf_counter()
    allowed_tables = {table.name for table in source.get_schema().tables}

    try:
        clean_sql = validate_sql(sql, allowed_tables, source.dialect)
        result = source.run(clean_sql, settings.max_rows)
    except UnsafeQueryError as error:
        raise QuestionError(str(error)) from error
    except QueryFailedError as error:
        # The first line says what is wrong, such as a misspelled column.
        raise QuestionError(f"The database says: {str(error).splitlines()[0]}") from error
    except QueryTimeoutError as error:
        raise QuestionError(TOO_SLOW) from error

    return _build_response(question, clean_sql, result, None, started, attempts=1)


def _build_response(
    question: str,
    sql: str,
    result: QueryResult,
    explanation: str | None,
    started: float,
    attempts: int,
) -> QueryResponse:
    return QueryResponse(
        question=question,
        sql=sql,
        columns=result.columns,
        rows=result.rows,
        row_count=len(result.rows),
        truncated=result.truncated,
        explanation=explanation,
        execution_ms=result.execution_ms,
        total_ms=round((time.perf_counter() - started) * 1000, 1),
        attempts=attempts,
    )


def _explain(
    question_message: str,
    result: QueryResult,
    source: DataSource,
    llm: LLMClient,
    settings: Settings,
) -> str | None:
    if not result.rows:
        return "No matching data was found."
    if not settings.share_results_with_llm:
        return None

    try:
        return llm.complete(
            prompts.build_explanation_instructions(source.uses_rupees),
            prompts.build_explanation_message(question_message, result),
        )
    except LLMError as error:
        # The table is still useful without an explanation, so do not fail.
        logger.warning("Explanation skipped: %s", error)
        return None
