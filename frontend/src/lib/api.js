/** All communication with the backend happens in this file. */

const API_URL = import.meta.env.VITE_API_URL ?? "";
const MAX_FILE_BYTES = 4 * 1024 * 1024; // The backend checks this again.

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status; // Undefined if the server could not be reached.
  }
}

/**
 * previous is the answer that a follow-up refers to: { question, sql }.
 * uploadKey opens the visitor's own file. Without it, the sample store is used.
 */
export function askQuestion(question, previous, signal, uploadKey) {
  return post("/api/query", { question, previous }, signal, uploadKey);
}

/** Runs edited or saved SQL. The backend checks it, and no AI is used. */
export function runSql(question, sql, signal, uploadKey) {
  return post("/api/sql", { question, sql }, signal, uploadKey);
}

export function getSuggestions(uploadKey) {
  return post("/api/suggestions", {}, undefined, uploadKey);
}

export function getSchema(signal, uploadKey) {
  return request("/api/schema", { signal, headers: getKeyHeader(uploadKey) });
}

export function uploadFile(file) {
  if (file.size > MAX_FILE_BYTES) {
    return Promise.reject(new ApiError("The file is too large. The limit is 4 MB."));
  }
  return request("/api/uploads", {
    method: "POST",
    headers: {
      "Content-Type": "application/octet-stream",
      "X-File-Name": encodeURIComponent(file.name), // Headers only allow simple characters.
    },
    body: file,
  });
}

export function deleteUpload(uploadKey) {
  return fetch(`${API_URL}/api/uploads`, {
    method: "DELETE",
    headers: getKeyHeader(uploadKey),
  });
}

function getKeyHeader(uploadKey) {
  return uploadKey ? { "X-Upload-Key": uploadKey } : {};
}

function post(path, body, signal, uploadKey) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...getKeyHeader(uploadKey) },
    body: JSON.stringify(body),
    signal,
  });
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(API_URL + path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error; // The user pressed Cancel.
    throw new ApiError("Could not reach the server. Check your connection and try again.");
  }

  const body = await response.json().catch(() => null);
  // While a free server wakes up, its host can answer with a web page, not JSON.
  if (!response.ok || body === null) {
    throw new ApiError(getErrorMessage(body), response.status);
  }
  return body;
}

/** Our own errors are text. FastAPI's validation errors are a list. */
function getErrorMessage(body) {
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) return "That is too short or too long. Questions can have 3 to 500 characters.";
  return "The server is starting or not available. Please try again in a minute.";
}
