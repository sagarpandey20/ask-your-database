import { formatColumnName } from "./format.js";

const ID_NAME = /(^|_)(id|code|number|no|phone|pin|zip|year)$/i;
const NUMBER_TYPE = /^(INTEGER|BIGINT|SMALLINT|REAL|NUMERIC|DOUBLE)/;
const TEXT_TYPE = /^(TEXT|VARCHAR|CHAR)/;
const MAX_STARTERS = 6;
const MAX_PER_TABLE = 2; // If there are several tables.

/**
 * Suggests first questions for a visitor's own data, by looking at its columns.
 * This is instant and uses none of the AI quota.
 */
export function makeStarters(tables) {
  const all = [];

  for (const { name, columns, rules = [] } of tables) {
    const questions = [];
    const numbers = columns.filter(({ name, type }) => isNumber(type) && !ID_NAME.test(name));
    const [day] = columns.filter(({ type }) => /^(DATE|TIMESTAMP)/.test(type));
    // The backend lists the values of columns that work well as groups.
    const [group] = columns.filter((column) =>
      rules.some((rule) => rule.startsWith(`${column.name} is one of`)),
    );
    const text = columns.find(({ type }) => TEXT_TYPE.test(type));

    const [first] = numbers;
    if (first && group) {
      questions.push(`What is the ${total(first.name)} for each ${readable(group.name)}?`);
    }
    if (first && day) questions.push(`Show the ${total(first.name)} by month`);
    if (first && text) {
      questions.push(`Which 5 rows have the highest ${readable(first.name)}?`);
    }
    if (first) questions.push(`What is the average ${readable(first.name)}?`);
    if (group) questions.push(`How many rows are there for each ${readable(group.name)}?`);
    questions.push(`How many rows are in ${readable(name)}?`);
    all.push(...(tables.length > 1 ? questions.slice(0, MAX_PER_TABLE) : questions));
  }
  return [...new Set(all)].slice(0, MAX_STARTERS);
}

const isNumber = (type) => NUMBER_TYPE.test(type);
const readable = (name) => formatColumnName(name).toLowerCase();
/** total_sales already contains the word, so do not write "total total sales". */
const total = (name) => (/^(total|sum)_/.test(name) ? readable(name) : `total ${readable(name)}`);
