import { Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import { formatValue } from "../../lib/format.js";
import ChartTooltip from "./ChartTooltip.jsx";
import Legend from "./Legend.jsx";
import { SERIES_COLORS } from "./theme.js";

/** Shows parts of a whole. The key lists every percentage, so colour is not needed. */
export default function PieView({ data, line }) {
  const total = data.reduce((sum, item) => sum + item[line.key], 0);
  const slices = data.map((item, i) => ({ ...item, fill: SERIES_COLORS[i] }));
  const items = slices.map((slice) => {
    const percent = total === 0 ? 0 : (slice[line.key] / total) * 100;
    return {
      name: slice.label,
      color: slice.fill,
      value: `${percent.toFixed(1)}% (${formatValue(slice[line.key], line.column)})`,
    };
  });

  return (
    <>
      <Legend items={items} />
      <ResponsiveContainer width="100%" height={300}>
        <PieChart>
          <Tooltip content={<ChartTooltip lines={[line]} />} />
          <Pie
            data={slices}
            dataKey={line.key}
            nameKey="label"
            startAngle={90}
            endAngle={-270}
            stroke="white"
            strokeWidth={2}
            isAnimationActive={false}
          />
        </PieChart>
      </ResponsiveContainer>
    </>
  );
}
