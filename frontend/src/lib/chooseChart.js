/**
 * Decides how to show a result, by looking at the shape of the data.
 *
 * This file only decides. It does not draw anything, so it is easy to test.
 *
 *   one row with numbers         -> large figures
 *   a time column and numbers    -> area or line chart
 *   parts of a whole             -> pie chart, if the question asks for shares
 *   names and numbers            -> bar chart
 *   anything else                -> table
 */

import { isMoneyColumn } from "./format.js";

const MAX_FIGURES = 4;
const MAX_BARS = 20;
const MAX_PIE_SLICES = 5;
const MAX_SERIES = 3;
const MIN_TIME_POINTS = 3;

const TIME_NAME = /(^|_)(year|quarter|month|week|day)$/i;
const TIME_TEXT = /^(\d{4}-\d{2}(-\d{2})?(T.*)?|[A-Z][a-z]{2,8} \d{4})$/;
const ID_NAME = /(^|_)id$/i;
const PERCENT = /(percent|pct|rate|ratio|growth|share)/i;
const AVERAGE = /(avg|average|mean|median)/i;
const ASKS_FOR_SHARE = /\b(share|percent|percentage|proportion|breakdown|distribution|split)\b/i;
const HAS_LIMIT = /\bLIMIT\b/i;

export function chooseChart({ columns, rows, question = "", sql = "", truncated = false }) {
  const table = { best: "table", views: ["table"] };
  if (rows.length === 0 || truncated) return table;

  const kinds = columns.map((name, index) => getKind(name, rows.map((row) => row[index])));
  const indexesOf = (kind) => columns.map((_, i) => i).filter((i) => kinds[i] === kind);
  const measures = withoutRepeatedTotals(indexesOf("number"), rows);
  const times = indexesOf("time");
  const names = indexesOf("text");
  if (measures.length === 0) return table;

  if (rows.length === 1 && measures.length <= MAX_FIGURES) {
    return { best: "figures", views: ["figures", "table"], labelIndex: names[0], series: measures };
  }

  // Charts below need one column of labels, with no label repeated. If there are
  // several time columns, such as month and year, use the one that never repeats.
  const isUnique = (i) => new Set(rows.map((row) => row[i])).size === rows.length;
  const labels = [...(times.length > 1 ? times.filter(isUnique).slice(0, 1) : times), ...names];
  if (labels.length !== 1 || !isUnique(labels[0])) return table;
  const [labelIndex] = labels;
  const isTime = times.includes(labelIndex);

  const series = getComparableSeries(measures, columns, rows);
  const isTotal = series.length === 1 && canBeAdded(columns[series[0]], rows, series[0]);

  if (isTime && rows.length >= MIN_TIME_POINTS) {
    return {
      best: isTotal ? "area" : "line",
      views: series.length === 1 ? ["area", "line", "bar", "table"] : ["line", "bar", "table"],
      labelIndex,
      series,
      isTime: true,
    };
  }

  if (rows.length < 2 || rows.length > MAX_BARS) return table;

  // "Top 5" results are not a whole, so a pie of them would be misleading.
  const canBePie = isTotal && rows.length <= MAX_PIE_SLICES && !HAS_LIMIT.test(sql);
  return {
    best: canBePie && ASKS_FOR_SHARE.test(question) ? "pie" : "bar",
    views: canBePie ? ["bar", "pie", "table"] : ["bar", "table"],
    labelIndex,
    series,
  };
}

/** Rows in the order a chart should draw them. Time always runs forwards. */
export function getChartRows({ rows, labelIndex, isTime }) {
  if (!isTime) return rows;
  return [...rows].sort((a, b) => getTimeOrder(a[labelIndex]) - getTimeOrder(b[labelIndex]));
}

function getTimeOrder(value) {
  if (typeof value === "number") return value;
  return Date.parse(/^\d/.test(value) ? value : `1 ${value}`);
}

function getKind(name, values) {
  const known = values.filter((value) => value !== null);
  if (known.length === 0) return "text";

  if (known.every((value) => typeof value === "number")) {
    if (ID_NAME.test(name)) return "id";
    return TIME_NAME.test(name) && known.every(Number.isInteger) ? "time" : "number";
  }
  const isTime = known.length === values.length && known.every((value) => TIME_TEXT.test(value));
  return isTime ? "time" : "text";
}

/**
 * A column with the same number in every row, such as a grand total beside each
 * share, says nothing about the rows. It stays in the table but not in the chart.
 */
function withoutRepeatedTotals(measures, rows) {
  const varying = measures.filter((i) => rows.some((row) => row[i] !== rows[0][i]));
  return varying.length > 0 ? varying : measures;
}

/**
 * Picks the columns that can share one axis: the first one, plus others with the
 * same unit and a similar size. Revenue next to an order count would be
 * unreadable, so the order count stays in the table.
 */
function getComparableSeries(measures, columns, rows) {
  const getUnit = (i) => {
    if (PERCENT.test(columns[i])) return "percent";
    return isMoneyColumn(columns[i]) ? "money" : "count";
  };
  const getMax = (i) => Math.max(...rows.map((row) => Math.abs(row[i] ?? 0)));

  const [first] = measures;
  return measures
    .filter((i) => {
      const [small, large] = [getMax(first), getMax(i)].sort((a, b) => a - b);
      return getUnit(i) === getUnit(first) && large <= small * 20;
    })
    .slice(0, MAX_SERIES);
}

/** Adding averages or percentages together would be meaningless. */
function canBeAdded(name, rows, index) {
  if (PERCENT.test(name) || AVERAGE.test(name)) return false;
  return rows.every((row) => row[index] !== null && row[index] >= 0);
}
