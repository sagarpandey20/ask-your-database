import assert from "node:assert/strict";
import { test } from "vitest";

import { formatShort, formatValue, showRupees } from "./format.js";
import { makeStarters } from "./starters.js";

const ORDERS = {
  name: "orders",
  columns: [
    { name: "order_id", type: "INTEGER" },
    { name: "city", type: "TEXT" },
    { name: "total_sales", type: "REAL" },
    { name: "order_date", type: "DATE" },
  ],
  rules: ["city is one of: 'Delhi', 'Pune'"],
};

test("first questions use the columns of the file, but not its IDs", () => {
  const questions = makeStarters([ORDERS]);
  assert.ok(questions.includes("What is the total sales for each city?"));
  assert.ok(questions.includes("Show the total sales by month"));
  assert.ok(questions.every((question) => !question.includes("order id")));
});

test("a file with only text still gets a question", () => {
  const table = { name: "notes", columns: [{ name: "note", type: "TEXT" }] };
  assert.deepEqual(makeStarters([table]), ["How many rows are in notes?"]);
});

test("the rupee sign is left out when the currency is unknown", () => {
  showRupees(false);
  assert.equal(formatValue(723173.32, "total_revenue"), "7,23,173.32");
  assert.equal(formatShort(723173, "total_revenue"), "7.2L");
  showRupees(true);
  assert.equal(formatShort(723173, "total_revenue"), "₹7.2L");
});

test("several tables each get a few questions, also with PostgreSQL types", () => {
  const products = {
    name: "products",
    columns: [{ name: "price", type: "NUMERIC(10, 2)" }, { name: "title", type: "VARCHAR(80)" }],
  };
  assert.deepEqual(makeStarters([products, ORDERS]), [
    "Which 5 rows have the highest price?",
    "What is the average price?",
    "What is the total sales for each city?",
    "Show the total sales by month",
  ]);
});
