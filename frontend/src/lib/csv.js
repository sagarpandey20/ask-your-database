/** Creates CSV files, which open in Excel and Google Sheets. */

/**
 * Text that starts with one of these could run as a formula in Excel. This trick
 * is called CSV injection. A leading apostrophe makes Excel treat it as text.
 */
const FORMULA_START = /^[=+\-@\t\r]/;

export function toCsv(columns, rows) {
  return [columns, ...rows].map((row) => row.map(toCell).join(",")).join("\r\n");
}

function toCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value !== "string") return String(value);

  const text = FORMULA_START.test(value) ? `'${value}` : value;
  // Commas, quotes and new lines have a meaning in CSV, so wrap them in quotes.
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function downloadCsv(question, columns, rows) {
  // The first character tells Excel that the file uses UTF-8, for names like "José".
  const file = new Blob(["\uFEFF", toCsv(columns, rows)], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = `${toFileName(question)}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
}

export function toFileName(question) {
  const name = question.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return name.slice(0, 60) || "result";
}
