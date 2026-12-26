import { getChartRows } from "../../lib/chooseChart.js";
import { formatColumnName, formatValue } from "../../lib/format.js";
import BarView from "./BarView.jsx";
import PieView from "./PieView.jsx";
import TimeView from "./TimeView.jsx";

/** Prepares the rows for Recharts and picks the right drawing component. */
export default function Chart({ type, chart, columns, rows }) {
  const { labelIndex, series, isTime } = chart;

  // Recharts wants objects: { label: "Smart Watch", s1: 723173.32 }
  const data = getChartRows({ rows, labelIndex, isTime }).map((row) => ({
    label: String(formatValue(row[labelIndex], columns[labelIndex])),
    ...Object.fromEntries(series.map((index) => [`s${index}`, row[index]])),
  }));
  const lines = series.map((index) => ({
    key: `s${index}`,
    column: columns[index],
    name: formatColumnName(columns[index]),
  }));
  const summary = `${lines.map((line) => line.name).join(" and ")} by ${formatColumnName(
    columns[labelIndex],
  ).toLowerCase()}`;

  return (
    <figure aria-label={`Chart: ${summary}. Choose Table to read every value.`}>
      <figcaption className="mb-3 text-muted">{summary}</figcaption>
      {type === "bar" && <BarView data={data} lines={lines} />}
      {type === "pie" && <PieView data={data} line={lines[0]} />}
      {(type === "line" || type === "area") && (
        <TimeView data={data} lines={lines} isArea={type === "area"} />
      )}
    </figure>
  );
}
