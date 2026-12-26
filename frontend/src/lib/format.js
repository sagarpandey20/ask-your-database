/** Turns raw database values into text that is easy to read. */

const MONEY = /(revenue|profit|price|cost|amount|spent|spend)/i;
const COUNT = /(count|number|quantity|percent|pct|rate|ratio|growth)/i;
const PLAIN_NUMBER = /(^|_)(id|year)$/i;
const DATE = /^(\d{4})-(\d{2})-(\d{2})(T00:00:00.*)?$/;

/** total_revenue becomes "Total revenue". */
export function formatColumnName(name) {
  const words = name.replaceAll("_", " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function isMoneyColumn(name) {
  return MONEY.test(name) && !COUNT.test(name);
}

export function formatValue(value, columnName) {
  if (value === null || value === undefined) return "–";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return formatNumber(value, columnName);

  const date = DATE.exec(value);
  return date ? formatDate(date, columnName) : value;
}

/** Uses Indian grouping, so 723173.32 becomes ₹7,23,173.32. */
function formatNumber(value, columnName) {
  if (PLAIN_NUMBER.test(columnName)) return String(value);

  if (isMoneyColumn(columnName)) {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
      maximumFractionDigits: 2,
    }).format(value);
  }
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);
}

function formatDate([, year, month, day], columnName) {
  const isMonth = /month/i.test(columnName) && day === "01";
  return new Intl.DateTimeFormat("en-IN", {
    day: isMonth ? undefined : "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC", // Without this, a date could move to the previous day.
  }).format(Date.UTC(year, month - 1, day));
}
