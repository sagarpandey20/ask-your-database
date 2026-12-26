import {
  Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

import { formatShort } from "../../lib/format.js";
import ChartTooltip from "./ChartTooltip.jsx";
import Legend from "./Legend.jsx";
import { GRID_COLOR, LABEL_STYLE, SERIES_COLORS } from "./theme.js";

/** Line or area chart. The horizontal axis always runs from old to new. */
export default function TimeView({ data, lines, isArea }) {
  return (
    <>
      {lines.length > 1 && (
        <Legend items={lines.map(({ name }, i) => ({ name, color: SERIES_COLORS[i] }))} />
      )}
      <ResponsiveContainer width="100%" height={340}>
        <ComposedChart data={data} margin={{ top: 10, right: 20 }}>
          <CartesianGrid vertical={false} stroke={GRID_COLOR} />
          <XAxis
            dataKey="label"
            tick={LABEL_STYLE}
            tickLine={false}
            axisLine={{ stroke: GRID_COLOR }}
            minTickGap={24}
          />
          <YAxis
            width={64}
            tick={LABEL_STYLE}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => formatShort(value, lines[0].column)}
          />
          <Tooltip content={<ChartTooltip lines={lines} />} cursor={{ stroke: "#526b73" }} />
          {lines.map(({ key }, i) => {
            const style = {
              dataKey: key,
              stroke: SERIES_COLORS[i],
              strokeWidth: 2,
              activeDot: { r: 5, stroke: "white", strokeWidth: 2 },
              isAnimationActive: false,
            };
            return isArea ? (
              <Area key={key} {...style} fill={SERIES_COLORS[i]} fillOpacity={0.12} />
            ) : (
              <Line key={key} {...style} dot={false} />
            );
          })}
        </ComposedChart>
      </ResponsiveContainer>
    </>
  );
}
