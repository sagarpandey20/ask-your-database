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
 * dataKey opens the visitor's own file or database. Without it, the sample store is used.
 */
export function askQuestion(question, previous, signal, dataKey) {
  return post("/api/query", { question, previous }, signal, dataKey);
}

/** Runs edited or saved SQL. The backend checks it, and no AI is used. */
export function runSql(question, sql, signal, dataKey) {
  return post("/api/sql", { question, sql }, signal, dataKey);
}

export function getSuggestions(dataKey) {
  return post("/api/suggestions", {}, undefined, dataKey);
}

export function getSchema(signal, dataKey) {
  return request("/api/schema", { signal, headers: getKeyHeader(dataKey) });
}

export async function uploadFile(file) {
  if (file.size > MAX_FILE_BYTES) {
    throw new ApiError("The file is too large. The limit is 4 MB.");
  }
  const { file_name: name, ...data } = await request("/api/uploads", {
    method: "POST",
    headers: {
      "Content-Type": "application/octet-stream",
      "X-File-Name": encodeURIComponent(file.name), // Headers only allow simple characters.
    },
    body: file,
  });
  return { kind: "file", name, ...data };
}

/** The address contains a password, so it is sent in the body and not in the URL. */
export async function connectDatabase(address) {
  const { database_name: name, ...data } = await post("/api/connections", { address });
  return { kind: "database", name, ...data };
}

/** Deletes a file, or disconnects a database. */
export function removeOwnData({ kind, key }) {
  const path = kind === "file" ? "/api/uploads" : "/api/connections";
  return fetch(API_URL + path, { method: "DELETE", headers: getKeyHeader(key) });
}

function getKeyHeader(dataKey) {
  return dataKey ? { "X-Upload-Key": dataKey } : {};
}

function post(path, body, signal, dataKey) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...getKeyHeader(dataKey) },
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
