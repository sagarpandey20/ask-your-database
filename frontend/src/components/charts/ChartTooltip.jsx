import { formatValue } from "../../lib/format.js";

/** The small box that appears when the pointer is over a chart. */
export default function ChartTooltip({ active, payload, label, lines }) {
  if (!active || !payload?.length) return null;

  return (
    <div className="rounded-lg border border-line bg-white px-3.5 py-2.5 shadow-sm">
      <p className="font-medium">{label || payload[0].payload.label}</p>
      {payload.map((item) => {
        const line = lines.find(({ key }) => key === item.dataKey) ?? lines[0];
        return (
          <p key={line.key} className="mt-1 text-muted">
            {line.name}: <span className="text-ink">{formatValue(item.value, line.column)}</span>
          </p>
        );
      })}
    </div>
  );
}
