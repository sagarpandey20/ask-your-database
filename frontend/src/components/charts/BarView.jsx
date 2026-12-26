import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatShort } from "../../lib/format.js";
import ChartTooltip from "./ChartTooltip.jsx";
import Legend from "./Legend.jsx";
import { GRID_COLOR, LABEL_STYLE, SERIES_COLORS } from "./theme.js";

const BAR_SIZE = 20;
const ROW_GAP = 22;

/** Horizontal bars, because long names are easy to read beside them. */
export default function BarView({ data, lines }) {
  const height = data.length * (lines.length * (BAR_SIZE + 2) + ROW_GAP) + 10;
  const longestLabel = Math.max(...data.map(({ label }) => label.length));
  const labelWidth = Math.min(170, longestLabel * 8 + 16);

  return (
    <>
      {lines.length > 1 && (
        <Legend items={lines.map(({ name }, i) => ({ name, color: SERIES_COLORS[i] }))} />
      )}
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} layout="vertical" barGap={2} margin={{ right: 64 }}>
          {/* Each bar shows its own value, so the number axis is not needed. */}
          <XAxis type="number" hide domain={[(min) => Math.min(0, min), "dataMax"]} />
          <YAxis
            type="category"
            dataKey="label"
            width={labelWidth}
            interval={0}
            tick={LABEL_STYLE}
            tickLine={false}
            axisLine={{ stroke: GRID_COLOR }}
          />
          <Tooltip content={<ChartTooltip lines={lines} />} cursor={{ fill: "#eff5f4" }} />
          {lines.map(({ key, column }, i) => (
            <Bar
              key={key}
              dataKey={key}
              fill={SERIES_COLORS[i]}
              barSize={BAR_SIZE}
              radius={[0, 4, 4, 0]}
              isAnimationActive={false}
            >
              <LabelList
                dataKey={key}
                position="right"
                formatter={(value) => (value === null ? "" : formatShort(value, column))}
                fill="#14323a"
                fontSize={14}
              />
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    </>
  );
}
