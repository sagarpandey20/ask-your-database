import { formatColumnName, formatValue } from "../../lib/format.js";

/** One row of numbers, shown large. */
export default function Figures({ chart, columns, rows }) {
  const [row] = rows;

  return (
    <div>
      {chart.labelIndex !== undefined && (
        <p className="text-xl font-medium">
          {formatValue(row[chart.labelIndex], columns[chart.labelIndex])}
        </p>
      )}
      <dl className="flex flex-wrap gap-x-14 gap-y-6">
        {chart.series.map((index) => (
          <div key={index} className="flex flex-col-reverse">
            <dt className="text-muted">{formatColumnName(columns[index])}</dt>
            <dd className="text-5xl font-bold tracking-tight">
              {formatValue(row[index], columns[index])}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
