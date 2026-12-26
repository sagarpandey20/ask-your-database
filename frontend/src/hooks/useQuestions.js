import { useRef, useState } from "react";

import { askQuestion } from "../lib/api.js";
import { loadHistory, saveHistory } from "../lib/historyStorage.js";

/**
 * Everything the page remembers about questions.
 *
 * Keeping it here means the components only have to display things.
 */
export function useQuestions() {
  const [history, setHistory] = useState(loadHistory);
  const [selectedId, setSelectedId] = useState(null);
  const [pendingQuestion, setPendingQuestion] = useState(null);
  const [error, setError] = useState(null);
  const controller = useRef(null);

  async function ask(question) {
    controller.current?.abort(); // Only the newest question matters.
    const current = new AbortController();
    controller.current = current;

    setSelectedId(null);
    setError(null);
    setPendingQuestion(question);

    try {
      const response = await askQuestion(question, current.signal);
      const entry = { id: crypto.randomUUID(), askedAt: Date.now(), response };
      setHistory((entries) => saveHistory([entry, ...entries]));
      setSelectedId(entry.id);
    } catch (problem) {
      if (problem.name !== "AbortError") setError({ question, message: problem.message });
    } finally {
      // A newer question may have started. If so, it is still loading.
      if (controller.current === current) setPendingQuestion(null);
    }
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
    setHistory(saveHistory([]));
    setSelectedId(null);
  }

  return {
    history,
    selected: history.find((entry) => entry.id === selectedId) ?? null,
    pendingQuestion,
    error,
    ask,
    cancel,
    select,
    clearHistory,
  };
}
