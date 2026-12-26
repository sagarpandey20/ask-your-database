/** Run with: npm test */

import assert from "node:assert/strict";
import { test } from "vitest";

import { chooseChart, getChartRows } from "./chooseChart.js";
import { formatShort, formatValue } from "./format.js";

const MONTHS = ["2026-09-01", "2026-10-01", "2026-11-01"];
const PRODUCTS = [["Smart Watch", 700], ["Running Shoes", 600], ["Air Fryer", 400]];

const choose = (columns, rows, extra) => chooseChart({ columns, rows, ...extra });

test("one number is shown as a large figure", () => {
  assert.equal(choose(["total_revenue"], [[902619]]).best, "figures");
});

test("one named row is a figure with a label", () => {
  const chart = choose(["category", "profit"], [["Fashion", 921187]]);
  assert.equal(chart.best, "figures");
  assert.equal(chart.labelIndex, 0);
});

test("a total over time is an area chart", () => {
  const rows = MONTHS.map((month, i) => [month, i * 100]);
  assert.equal(choose(["month", "total_revenue"], rows).best, "area");
});

test("an average over time is a line chart, because averages do not add up", () => {
  const rows = MONTHS.map((month, i) => [month, i * 100]);
  assert.equal(choose(["month", "average_order_amount"], rows).best, "line");
});

test("two years side by side are two lines", () => {
  const rows = [[1, 10, 12], [2, 11, 14], [3, 9, 15]];
  const chart = choose(["month", "revenue_2025", "revenue_2026"], rows);
  assert.equal(chart.best, "line");
  assert.deepEqual(chart.series, [1, 2]);
});

test("an extra year column does not stop a monthly chart", () => {
  const rows = MONTHS.map((month, i) => [month, 2026, i * 100]);
  const chart = choose(["month", "year", "revenue"], rows);
  assert.equal(chart.best, "area");
  assert.equal(chart.labelIndex, 0);
});

test("time runs forwards, even if the query sorted it backwards", () => {
  const rows = [["2026-11", 3], ["2026-10", 2], ["2026-09", 1]];
  const chart = choose(["month", "orders"], rows);
  assert.deepEqual(getChartRows({ ...chart, rows }).map((row) => row[1]), [1, 2, 3]);
});

test("names with numbers are a bar chart", () => {
  assert.equal(choose(["name", "total_revenue"], PRODUCTS).best, "bar");
});

test("an id column is ignored", () => {
  const chart = choose(["product_id", "name", "revenue"], [[7, "A", 5], [8, "B", 3]]);
  assert.equal(chart.best, "bar");
  assert.deepEqual(chart.series, [2]);
});

test("a question about shares is a pie chart", () => {
  const chart = choose(["method", "payments"], PRODUCTS, { question: "Show the share of each" });
  assert.equal(chart.best, "pie");
});

test("a top 5 list is never a pie, because it is not a whole", () => {
  const chart = choose(["name", "revenue"], PRODUCTS, {
    question: "share of top products",
    sql: "SELECT name FROM products LIMIT 5",
  });
  assert.equal(chart.best, "bar");
  assert.ok(!chart.views.includes("pie"));
});

test("revenue and an order count do not share an axis", () => {
  const rows = [["Pune", 50000, 40], ["Delhi", 40000, 35]];
  assert.deepEqual(choose(["city", "revenue", "order_count"], rows).series, [1]);
});

test("a grand total repeated in every row is left out of the chart", () => {
  const rows = [["upi", 60, 100, 60], ["card", 40, 100, 40]];
  const columns = ["method", "method_revenue", "total_revenue", "revenue_percentage"];
  const chart = choose(columns, rows, { question: "Show the share of revenue" });
  assert.deepEqual(chart.series, [1]);
  assert.equal(chart.best, "pie");
});

test("results that no chart can show clearly stay as a table", () => {
  const many = Array.from({ length: 21 }, (_, i) => [`Product ${i}`, i]);
  assert.equal(choose(["name", "city"], [["Priya", "Pune"], ["Isha", "Delhi"]]).best, "table");
  assert.equal(choose(["name", "price"], many).best, "table");
  assert.equal(choose(["name", "price"], PRODUCTS, { truncated: true }).best, "table");
  assert.equal(choose(["name", "price"], []).best, "table");
  assert.equal(choose(["city", "price"], [["Pune", 1], ["Pune", 2]]).best, "table");
});

test("values are formatted for Indian readers", () => {
  assert.equal(formatValue(723173.32, "total_revenue"), "₹7,23,173.32");
  assert.equal(formatValue(2640, "order_count"), "2,640");
  assert.equal(formatValue(2026, "year"), "2026");
  assert.equal(formatValue("2026-11", "month"), "Nov 2026");
  assert.equal(formatValue(null, "city"), "–");
  assert.equal(formatValue("cash_on_delivery", "method"), "Cash on delivery");
  assert.equal(formatShort(723173, "revenue"), "₹7.2L");
  assert.equal(formatShort(12500000, "revenue"), "₹1.3Cr");
  assert.equal(formatShort(400, "orders"), "400");
});
