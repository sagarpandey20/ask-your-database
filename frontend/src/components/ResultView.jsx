import { lazy, Suspense, useState } from "react";

import { chooseChart } from "../lib/chooseChart.js";
import Figures from "./charts/Figures.jsx";
import ResultsTable from "./ResultsTable.jsx";

// Recharts is large, so the browser downloads it only when a chart is needed.
const Chart = lazy(() => import("./charts/Chart.jsx"));

const VIEW_NAMES = {
  figures: "Figures",
  area: "Area",
  line: "Line",
  bar: "Bars",
  pie: "Pie",
  table: "Table",
};

/** Shows a result in the most suitable way, and lets the user switch. */
export default function ResultView({ response }) {
  const chart = chooseChart(response);
  const [view, setView] = useState(chart.best);

  return (
    <div>
      {chart.views.length > 1 && (
        <div role="group" aria-label="Show result as" className="mb-5 flex flex-wrap gap-2">
          {chart.views.map((name) => (
            <button
              key={name}
              type="button"
              onClick={() => setView(name)}
              aria-pressed={view === name}
              className="rounded-lg border border-line px-4 py-1.5 hover:border-ink aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white"
            >
              {VIEW_NAMES[name]}
            </button>
          ))}
        </div>
      )}

      {view === "table" && <ResultsTable {...response} />}
      {view === "figures" && <Figures chart={chart} {...response} />}
      {view !== "table" && view !== "figures" && (
        <Suspense fallback={<p className="py-20 text-muted">Drawing the chart…</p>}>
          <Chart type={view} chart={chart} columns={response.columns} rows={response.rows} />
        </Suspense>
      )}
    </div>
  );
}
