import { useEffect, useState } from "react";

import { getSchema } from "../lib/api.js";

/** Loads the database structure once, when the page opens. */
export function useSchema() {
  const [tables, setTables] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    getSchema(controller.signal)
      .then((schema) => setTables(schema.tables))
      .catch((problem) => {
        if (problem.name !== "AbortError") setError(problem.message);
      });
    return () => controller.abort();
  }, []);

  return { tables, error };
}
