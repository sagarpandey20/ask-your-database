import { useState } from "react";

import { connectDatabase, removeOwnData, uploadFile } from "../lib/api.js";

const STORAGE_KEY = "ask-your-database-own-data";

/**
 * The visitor's own file or database, or null for the sample store:
 * { kind: "file" or "database", name, key, uses_rupees, tables }
 *
 * sessionStorage is used, not localStorage, so the secret key disappears when
 * the browser tab is closed. A database password is never stored in the browser.
 */
export function useOwnData() {
  const [ownData, setOwnData] = useState(load);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  function change(next) {
    // The old data is no longer needed. If this fails, the server removes it later.
    if (ownData) removeOwnData(ownData).catch(() => {});
    save(next);
    setOwnData(next);
  }

  /** Returns true if it worked. */
  async function open(request) {
    setError(null);
    setIsLoading(true);
    try {
      change(await request());
      return true;
    } catch (problem) {
      setError(problem.message);
      return false;
    } finally {
      setIsLoading(false);
    }
  }

  return {
    ownData,
    isLoading,
    error,
    upload: (file) => open(() => uploadFile(file)),
    connect: (address) => open(() => connectDatabase(address)),
    remove: () => {
      setError(null);
      change(null);
    },
  };
}

function load() {
  try {
    const ownData = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
    return ownData?.key && Array.isArray(ownData.tables) ? ownData : null;
  } catch {
    return null;
  }
}

function save(ownData) {
  try {
    if (ownData) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(ownData));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage is blocked. The data still works until the page is refreshed.
  }
}
