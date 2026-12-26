/** Uses the page like a person would: typing, clicking and reading. */

import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import Workspace from "./Workspace.jsx";

const ANSWER = {
  question: "What is the total revenue?",
  sql: "SELECT 902619 AS total_revenue",
  columns: ["total_revenue"],
  rows: [[902619]],
  row_count: 1,
  truncated: false,
  explanation: "The store earned a lot.",
  execution_ms: 4,
  total_ms: 2100,
  attempts: 1,
};

let replies; // What the pretend backend answers, for each address.

const reply = (status, body) => () =>
  Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) });

/** Never answers, but stops with an error when the user cancels. */
const neverReply = (options) =>
  new Promise((_, reject) => {
    options.signal.addEventListener("abort", () =>
      reject(new DOMException("Cancelled", "AbortError")),
    );
  });

beforeEach(() => {
  const stored = new Map();
  vi.stubGlobal("localStorage", {
    getItem: (key) => stored.get(key) ?? null,
    setItem: (key, value) => stored.set(key, value),
  });

  replies = {
    "/api/schema": reply(200, { tables: [{ name: "orders", columns: [] }] }),
    "/api/query": reply(200, ANSWER),
  };
  vi.stubGlobal("fetch", vi.fn((path, options) => replies[path](options)));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function ask(question = ANSWER.question) {
  const user = userEvent.setup();
  render(<Workspace />);
  await user.type(screen.getByLabelText("What do you want to know?"), `${question}{Enter}`);
  return user;
}

test("asking a question shows the answer, the explanation and the SQL", async () => {
  await ask();
  expect(await screen.findByText("₹9,02,619")).toBeTruthy();
  expect(screen.getByText("The store earned a lot.")).toBeTruthy();
  expect(screen.getByText("SQL written by the AI")).toBeTruthy();
});

test("a very short question cannot be sent", async () => {
  await ask("hi");
  expect(screen.getAllByRole("button", { name: "Ask" })[0].disabled).toBe(true);
  expect(fetch).not.toHaveBeenCalledWith("/api/query", expect.anything());
});

test("a refusal is explained, and Try again sends the question again", async () => {
  replies["/api/query"] = reply(422, { detail: "There is no weather data." });
  const user = await ask("What is the weather?");
  expect(await screen.findByText("There is no weather data.")).toBeTruthy();

  replies["/api/query"] = reply(200, ANSWER);
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("₹9,02,619")).toBeTruthy();
});

test("a stopped backend gives a clear message", async () => {
  replies["/api/query"] = () => Promise.reject(new TypeError("Failed to fetch"));
  await ask();
  expect(await screen.findByText(/Could not reach the server/)).toBeTruthy();
});

test("waiting can be cancelled", async () => {
  replies["/api/query"] = neverReply;
  const user = await ask();
  await user.click(await screen.findByRole("button", { name: "Cancel" }));
  expect(await screen.findByText("Try one of these")).toBeTruthy();
});

test("a follow-up sends the previous question and SQL", async () => {
  const user = await ask();
  await user.type(await screen.findByLabelText("Ask a follow-up"), "Only in Pune{Enter}");
  await screen.findByText(/Follow-up to/);

  const [, options] = fetch.mock.calls.findLast(([path]) => path === "/api/query");
  expect(JSON.parse(options.body)).toEqual({
    question: "Only in Pune",
    previous: { question: ANSWER.question, sql: ANSWER.sql },
  });
});

test("refused SQL stays in the editor, so that it can be fixed", async () => {
  replies["/api/sql"] = reply(422, { detail: "Only SELECT queries are allowed." });
  const user = await ask();
  await user.click(await screen.findByRole("button", { name: "Edit" }));

  const editor = screen.getByLabelText("Edit SQL");
  await user.clear(editor);
  await user.type(editor, "DROP TABLE orders");
  await user.click(screen.getByRole("button", { name: "Run query" }));

  expect(await screen.findByText("Only SELECT queries are allowed.")).toBeTruthy();
  expect(screen.getByLabelText("Edit SQL").value).toBe("DROP TABLE orders");
});

test("the history is still there after the page is opened again", async () => {
  await ask();
  await screen.findByText("₹9,02,619");
  cleanup();

  render(<Workspace />);
  expect(screen.getByRole("button", { name: ANSWER.question })).toBeTruthy();
});
