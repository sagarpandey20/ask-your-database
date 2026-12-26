import { useState } from "react";

import { loadList, SAVED, saveList } from "../lib/storage.js";

/** Queries the user chose to keep. Two queries are the same if their SQL is. */
export function useSavedQueries(uploadKey) {
  const list = uploadKey ? null : SAVED; // Queries about an upload are not stored.
  const [saved, setSaved] = useState(() => loadList(list));

  const isSaved = (sql) => saved.some((query) => query.sql === sql);

  function toggle({ question, sql }) {
    const others = saved.filter((query) => query.sql !== sql);
    setSaved(saveList(list, isSaved(sql) ? others : [{ question, sql }, ...others]));
  }

  return { saved, isSaved, toggle };
}
