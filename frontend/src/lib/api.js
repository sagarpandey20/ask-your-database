/** All communication with the backend happens in this file. */

const API_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {}

export function askQuestion(question, signal) {
  return request("/api/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
    signal,
  });
}

export function getSchema(signal) {
  return request("/api/schema", { signal });
}

async function request(path, options) {
  let response;
  try {
    response = await fetch(API_URL + path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error; // The user pressed Cancel.
    throw new ApiError("Could not reach the server. Check that the backend is running.");
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(getErrorMessage(body));
  return body;
}

/** Our own errors are text. FastAPI's validation errors are a list. */
function getErrorMessage(body) {
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) return "Use between 3 and 500 characters in your question.";
  return "The server did not respond properly. Check that the backend is running.";
}
