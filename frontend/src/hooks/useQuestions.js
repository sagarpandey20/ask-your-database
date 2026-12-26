import { useRef, useState } from "react";

import { askQuestion, runSql } from "../lib/api.js";
import { HISTORY, loadList, saveList } from "../lib/storage.js";

/**
 * Everything the page remembers about questions.
 *
 * Keeping it here means the components only have to display things.
 */
export function useQuestions() {
  const [history, setHistory] = useState(() => loadList(HISTORY));
  const [selectedId, setSelectedId] = useState(null);
  const [pendingQuestion, setPendingQuestion] = useState(null);
  const [error, setError] = useState(null);
  const controller = useRef(null);

  /** Sends a request, stopping an earlier one, and adds the answer to the history. */
  async function send(request, details) {
    controller.current?.abort(); // Only the newest request matters.
    const current = new AbortController();
    controller.current = current;

    const response = await request(current.signal);
    const entry = { id: crypto.randomUUID(), askedAt: Date.now(), response, ...details };
    setHistory((entries) => saveList(HISTORY, [entry, ...entries]));
    setSelectedId(entry.id);
  }

  /** The same, but the whole page shows that it is loading. */
  async function sendWithLoading(question, request, details) {
    setSelectedId(null);
    setError(null);
    setPendingQuestion(question);

    const sending = send(request, details);
    const current = controller.current;
    try {
      await sending;
    } catch (problem) {
      if (problem.name !== "AbortError") {
        const retry = () => sendWithLoading(question, request, details);
        setError({ question, message: problem.message, retry });
      }
    } finally {
      // A newer request may have started. If so, it is still loading.
      if (controller.current === current) setPendingQuestion(null);
    }
  }

  /** previous is only given for a follow-up question. */
  function ask(question, previous) {
    return sendWithLoading(question, (signal) => askQuestion(question, previous, signal), {
      previous,
    });
  }

  function runSaved({ question, sql }) {
    return sendWithLoading(question, (signal) => runSql(question, sql, signal), {
      source: "saved",
    });
  }

  /** Errors are passed on, so that the editor can show them beside the SQL. */
  function runEdited(question, sql) {
    return send((signal) => runSql(question, sql, signal), { source: "edited" });
  }

  function cancel() {
    controller.current?.abort();
  }

  function select(id) {
    cancel();
    setError(null);
    setSelectedId(id);
  }

  function clearHistory() {
    setHistory(saveList(HISTORY, []));
    setSelectedId(null);
  }

  return {
    history,
    selected: history.find((entry) => entry.id === selectedId) ?? null,
    pendingQuestion,
    error,
    ask,
    runSaved,
    runEdited,
    cancel,
    select,
    clearHistory,
  };
}
