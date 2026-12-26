import { useState } from "react";

import { loadList, SAVED, saveList } from "../lib/storage.js";

/** Queries the user chose to keep. Two queries are the same if their SQL is. */
export function useSavedQueries() {
  const [saved, setSaved] = useState(() => loadList(SAVED));

  const isSaved = (sql) => saved.some((query) => query.sql === sql);

  function toggle({ question, sql }) {
    const others = saved.filter((query) => query.sql !== sql);
    setSaved(saveList(SAVED, isSaved(sql) ? others : [{ question, sql }, ...others]));
  }

  return { saved, isSaved, toggle };
}
