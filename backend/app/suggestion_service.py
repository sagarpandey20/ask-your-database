"""Asks the AI for questions that suit the connected database."""

import json

from app import prompts
from app.api_models import DatabaseSchema
from app.llm_client import LLMClient, LLMError, remove_code_block

MAX_SUGGESTIONS = 6


def suggest_questions(schema: DatabaseSchema, llm: LLMClient) -> list[str]:
    reply = llm.complete(
        prompts.build_suggestion_instructions(schema), "Suggest questions."
    )

    # The AI should return a JSON list, but its reply is never trusted blindly.
    try:
        questions = json.loads(remove_code_block(reply))
    except json.JSONDecodeError:
        questions = None

    if not isinstance(questions, list):
        raise LLMError("Could not create suggestions. Please try again.")

    valid = [q.strip() for q in questions if isinstance(q, str) and 3 <= len(q.strip()) <= 500]
    if not valid:
        raise LLMError("Could not create suggestions. Please try again.")
    return valid[:MAX_SUGGESTIONS]
