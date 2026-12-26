/** All communication with the backend happens in this file. */

const API_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {}

/** previous is the answer that a follow-up refers to: { question, sql }. */
export function askQuestion(question, previous, signal) {
  return post("/api/query", { question, previous }, signal);
}

/** Runs edited or saved SQL. The backend checks it, and no AI is used. */
export function runSql(question, sql, signal) {
  return post("/api/sql", { question, sql }, signal);
}

export function getSuggestions() {
  return post("/api/suggestions", {});
}

export function getSchema(signal) {
  return request("/api/schema", { signal });
}

function post(path, body, signal) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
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
  if (!response.ok || body === null) throw new ApiError(getErrorMessage(body));
  return body;
}

/** Our own errors are text. FastAPI's validation errors are a list. */
function getErrorMessage(body) {
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) return "That is too short or too long. Questions can have 3 to 500 characters.";
  return "The server is starting or not available. Please try again in a minute.";
}
