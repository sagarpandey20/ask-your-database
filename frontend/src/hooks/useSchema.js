import { useEffect, useState } from "react";

import { getSchema } from "../lib/api.js";

const RETRY_AFTER_MS = 5_000;
const SLOW_AFTER_MS = 4_000;
const MAX_ATTEMPTS = 15;

/**
 * Loads the database structure when the page opens.
 *
 * The free server sleeps when nobody uses it and needs about a minute to wake
 * up, so we try again a few times. This also wakes it before the first question.
 */
export function useSchema() {
  const [tables, setTables] = useState(null);
  const [error, setError] = useState(null);
  const [isWaking, setIsWaking] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const slowTimer = setTimeout(() => setIsWaking(true), SLOW_AFTER_MS);
    let retryTimer;

    async function load(attempt) {
      try {
        setTables((await getSchema(controller.signal)).tables);
      } catch (problem) {
        if (problem.name === "AbortError") return;
        if (attempt === MAX_ATTEMPTS) {
          setError(problem.message);
          return;
        }
        setIsWaking(true);
        retryTimer = setTimeout(() => load(attempt + 1), RETRY_AFTER_MS);
      }
    }

    load(1);
    return () => {
      controller.abort();
      clearTimeout(slowTimer);
      clearTimeout(retryTimer);
    };
  }, []);

  return { tables, error, isWaking };
}
