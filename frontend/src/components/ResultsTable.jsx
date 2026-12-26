import { formatColumnName, formatValue } from "../lib/format.js";

export default function ResultsTable({ columns, rows, truncated }) {
  // A column of numbers is easier to compare when it is aligned to the right.
  const isNumeric = columns.map((_, index) =>
    rows.every((row) => row[index] === null || typeof row[index] === "number"),
  );
  const alignment = (index) => (isNumeric[index] ? "text-right tabular-nums" : "text-left");

  return (
    <div>
      <div className="max-h-[28rem] overflow-auto border-y border-ink" tabIndex={0}>
        <table className="w-full">
          <thead className="sticky top-0 bg-white">
            <tr>
              {columns.map((column, index) => (
                // Two columns can share a name, so the position is part of the key.
                <th
                  key={`${column}-${index}`}
                  scope="col"
                  className={`${alignment(index)} px-3 py-3 font-bold whitespace-nowrap first:pl-0 last:pr-0`}
                >
                  {formatColumnName(column)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex} className="border-t border-line">
                {row.map((value, index) => (
                  <td
                    key={index}
                    className={`${alignment(index)} px-3 py-3 first:pl-0 last:pr-0`}
                  >
                    {formatValue(value, columns[index])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-sm text-muted">
        {truncated
          ? `Showing the first ${rows.length} rows. There are more.`
          : `${rows.length} ${rows.length === 1 ? "row" : "rows"}`}
      </p>
    </div>
  );
}
