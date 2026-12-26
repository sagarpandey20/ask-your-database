import assert from "node:assert/strict";
import { test } from "node:test";

import { toCsv, toFileName } from "./csv.js";

test("a simple table becomes CSV", () => {
  assert.equal(toCsv(["name", "price"], [["Pan", 1299.5], ["Mat", null]]), "name,price\r\nPan,1299.5\r\nMat,");
});

test("commas, quotes and new lines are protected", () => {
  assert.equal(toCsv(["a"], [["x, y"], ['say "hi"'], ["1\n2"]]), 'a\r\n"x, y"\r\n"say ""hi"""\r\n"1\n2"');
});

test("text cannot run as a formula, but negative numbers still work", () => {
  assert.equal(toCsv(["a"], [["=1+1"], ["@cmd"], [-5]]), "a\r\n'=1+1\r\n'@cmd\r\n-5");
});

test("the file name comes from the question", () => {
  assert.equal(toFileName("Top 5 products?"), "top-5-products");
  assert.equal(toFileName("???"), "result");
});
