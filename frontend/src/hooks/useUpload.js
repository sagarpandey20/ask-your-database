import { useState } from "react";

import { deleteUpload, uploadFile } from "../lib/api.js";

const STORAGE_KEY = "ask-your-database-upload";

/**
 * The visitor's own file: { key, file_name, uses_rupees, tables }, or null.
 *
 * sessionStorage is used, not localStorage, so the secret key disappears when
 * the browser tab is closed.
 */
export function useUpload() {
  const [upload, setUpload] = useState(load);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState(null);

  function change(next) {
    // The old file is no longer needed. If this fails, the server deletes it later.
    if (upload) deleteUpload(upload.key).catch(() => {});
    save(next);
    setUpload(next);
  }

  async function send(file) {
    setError(null);
    setIsUploading(true);
    try {
      change(await uploadFile(file));
    } catch (problem) {
      setError(problem.message);
    } finally {
      setIsUploading(false);
    }
  }

  function remove() {
    setError(null);
    change(null);
  }

  return { upload, isUploading, error, send, remove };
}

function load() {
  try {
    const upload = JSON.parse(sessionStorage.getItem(STORAGE_KEY));
    return upload?.key && Array.isArray(upload.tables) ? upload : null;
  } catch {
    return null;
  }
}

function save(upload) {
  try {
    if (upload) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(upload));
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage is blocked. The file still works until the page is refreshed.
  }
}
