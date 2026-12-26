"""The heart of the project: question -> SQL -> validation -> result -> explanation."""

import logging
import re

from sqlalchemy import Engine

from app import prompts
from app.api_models import QueryResponse
from app.config import Settings
from app.llm_client import LLMClient, LLMError
from app.query_runner import QueryFailedError, QueryResult, QueryTimeoutError, run_query
from app.schema_service import get_database_schema
from app.sql_validator import UnsafeQueryError, validate_sql

logger = logging.getLogger("uvicorn.error")

# The first try plus one correction. A limit stops endless, costly AI calls.
MAX_ATTEMPTS = 2

CODE_BLOCK = re.compile(r"```(?:\w+)?\s*(.*?)```", re.DOTALL)


class QuestionError(Exception):
    """The question could not be answered. The message is safe to show to the user."""


def answer_question(
    question: str, engine: Engine, llm: LLMClient, settings: Settings
) -> QueryResponse:
    schema = get_database_schema(engine)
    allowed_tables = {table.name for table in schema.tables}
    instructions = prompts.build_sql_instructions(schema)
    message = prompts.build_question_message(question)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        reply = _remove_code_block(llm.complete(instructions, message))

        if reply.upper().startswith(prompts.CANNOT_ANSWER):
            reason = reply[len(prompts.CANNOT_ANSWER):].strip()
            raise QuestionError(reason or "This database cannot answer that question.")

        try:
            # Every attempt is validated. A corrected query gets no special trust.
            sql = validate_sql(reply, allowed_tables)
            result = run_query(engine, sql, settings.max_rows)
        except (UnsafeQueryError, QueryFailedError) as error:
            logger.warning("Attempt %d failed: %s", attempt, error)
            message = prompts.build_correction_message(question, reply, str(error))
            continue
        except QueryTimeoutError as error:
            raise QuestionError(
                "This question took too long to answer. Try a shorter time period."
            ) from error

        return QueryResponse(
            question=question,
            sql=sql,
            columns=result.columns,
            rows=result.rows,
            row_count=len(result.rows),
            truncated=result.truncated,
            explanation=_explain(question, result, llm, settings),
            execution_ms=result.execution_ms,
            attempts=attempt,
        )

    raise QuestionError(
        "I could not create a safe, working query for that. Try asking it differently."
    )


def _remove_code_block(reply: str) -> str:
    """The AI often wraps SQL in ```sql ... ```, which is not part of the query."""
    match = CODE_BLOCK.search(reply)
    return (match.group(1) if match else reply).strip()


def _explain(
    question: str, result: QueryResult, llm: LLMClient, settings: Settings
) -> str | None:
    if not result.rows:
        return "No matching data was found."
    if not settings.share_results_with_llm:
        return None

    try:
        return llm.complete(
            prompts.EXPLANATION_INSTRUCTIONS,
            prompts.build_explanation_message(question, result),
        )
    except LLMError as error:
        # The table is still useful without an explanation, so do not fail.
        logger.warning("Explanation skipped: %s", error)
        return None
