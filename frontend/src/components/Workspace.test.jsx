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

const UPLOAD = {
  key: "secret-key",
  file_name: "my-sales.csv",
  uses_rupees: false,
  tables: [{ name: "my_sales", columns: [{ name: "amount", type: "INTEGER" }], rules: [] }],
};

const CONNECTION = {
  key: "db.secret-key",
  database_name: "my_shop",
  uses_rupees: false,
  tables: [{ name: "users", columns: [{ name: "city", type: "TEXT" }], rules: [] }],
};
const ADDRESS = "postgresql://me:my-password@db.example.com/my_shop";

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
  for (const name of ["localStorage", "sessionStorage"]) {
    const stored = new Map();
    vi.stubGlobal(name, {
      getItem: (key) => stored.get(key) ?? null,
      setItem: (key, value) => stored.set(key, value),
      removeItem: (key) => stored.delete(key),
    });
  }

  replies = {
    "/api/uploads": reply(201, UPLOAD),
    "/api/connections": reply(201, CONNECTION),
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

async function chooseFile(name = "my-sales.csv") {
  const user = userEvent.setup();
  render(<Workspace />);
  const input = screen.getByLabelText("Choose a CSV or Excel file");
  await user.upload(input, new File(["amount\n5\n"], name));
  return user;
}

test("questions about an uploaded file send its key, and leave out the rupee sign", async () => {
  const user = await chooseFile();
  expect(await screen.findByText("my-sales.csv")).toBeTruthy();
  expect(screen.getByRole("button", { name: "What is the average amount?" })).toBeTruthy();

  await user.type(screen.getByLabelText("What do you want to know?"), "Total amount{Enter}");
  expect(await screen.findByText("9,02,619")).toBeTruthy();

  const [, options] = fetch.mock.calls.findLast(([path]) => path === "/api/query");
  expect(options.headers["X-Upload-Key"]).toBe("secret-key");
  expect(localStorage.getItem("ask-your-database-history")).toBeNull();
});

test("a file that cannot be used is explained, and the sample store stays", async () => {
  replies["/api/uploads"] = reply(422, { detail: "The file is empty." });
  await chooseFile();
  expect(await screen.findByText("The file is empty.")).toBeTruthy();
  expect(screen.getByText("the sample store")).toBeTruthy();
});

test("deleting the file goes back to the sample store", async () => {
  const user = await chooseFile();
  await user.click(await screen.findByRole("button", { name: "Delete file" }));
  expect(await screen.findByText("the sample store")).toBeTruthy();
  expect(fetch).toHaveBeenCalledWith(
    "/api/uploads",
    expect.objectContaining({ method: "DELETE" }),
  );
});

async function connect() {
  const user = userEvent.setup();
  render(<Workspace />);
  await user.click(screen.getByRole("button", { name: "Connect a database" }));
  await user.type(screen.getByLabelText("PostgreSQL connection address"), ADDRESS);
  await user.click(screen.getByRole("button", { name: "Connect" }));
  return user;
}

test("connecting a database never stores the password in the browser", async () => {
  const setItem = vi.spyOn(sessionStorage, "setItem");
  const user = await connect();
  expect(await screen.findByText("my_shop")).toBeTruthy();
  expect(screen.queryByLabelText("PostgreSQL connection address")).toBeNull();

  expect(setItem).toHaveBeenCalled();
  expect(JSON.stringify(setItem.mock.calls)).not.toContain("my-password");

  await user.click(screen.getByRole("button", { name: "Disconnect" }));
  expect(await screen.findByText("the sample store")).toBeTruthy();
  expect(fetch).toHaveBeenCalledWith(
    "/api/connections",
    expect.objectContaining({ method: "DELETE", headers: { "X-Upload-Key": "db.secret-key" } }),
  );
});

test("a failed connection is explained, and the address can be corrected", async () => {
  replies["/api/connections"] = reply(422, { detail: "The user name or password is wrong." });
  await connect();
  expect(await screen.findByText("The user name or password is wrong.")).toBeTruthy();
  expect(screen.getByLabelText("PostgreSQL connection address").value).toBe(ADDRESS);
});
