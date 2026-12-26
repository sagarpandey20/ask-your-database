"""Measures how often the real AI gives the right answer.

Run from the backend folder:  python -m evaluation.run

This is separate from the automatic tests, because it uses your AI quota and an
AI can give a different reply each time.
"""

import time

from app.config import get_settings
from app.data_source import PostgresSource
from app.database import get_engine
from app.llm_client import LLMError, get_llm_client
from app.query_runner import run_query
from app.query_service import QuestionError, answer_question
from evaluation.compare import same_answer
from evaluation.questions import CASES, Case

SECONDS_BETWEEN_QUESTIONS = 7  # Stays below a limit of 10 requests per minute.


def check(case: Case) -> tuple[str, str]:
    """Return the result and, if it was not right, some details."""
    # Explanations are not needed here, and skipping them halves the AI calls.
    settings = get_settings().model_copy(update={"share_results_with_llm": False})
    try:
        answer = answer_question(
            case.question, PostgresSource(get_engine()), get_llm_client(), settings
        )
    except QuestionError as error:
        return ("RIGHT", "") if case.sql is None else ("WRONG", f"Refused: {error}")
    except LLMError as error:
        return "SKIPPED", str(error)

    if case.sql is None:
        return "WRONG", f"Should have refused, but ran:\n{answer.sql}"

    expected = run_query(get_engine(), case.sql, settings.max_rows)
    if same_answer(expected.rows, answer.rows, case.ordered):
        return "RIGHT", ""
    return "WRONG", f"Expected: {expected.rows[:3]}\nGot:      {answer.rows[:3]}\n{answer.sql}"


def main() -> None:
    print(f"Model: {get_settings().llm_model}\n")
    results = []

    for number, case in enumerate(CASES):
        if number > 0:
            time.sleep(SECONDS_BETWEEN_QUESTIONS)
        result, details = check(case)
        results.append(result)
        print(f"{result:8}{case.question}", flush=True)
        if details:
            print("        " + details.replace("\n", "\n        "), flush=True)

    answered = len(results) - results.count("SKIPPED")
    print(f"\n{results.count('RIGHT')} of {answered} right, {results.count('SKIPPED')} skipped")


if __name__ == "__main__":
    main()
