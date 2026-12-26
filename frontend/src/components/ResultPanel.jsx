import ResultsTable from "./ResultsTable.jsx";
import SqlBlock from "./SqlBlock.jsx";

export default function ResultPanel({ entry, onAskAgain }) {
  const { response, askedAt } = entry;
  const time = new Date(askedAt).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });

  return (
    <article>
      <h2 className="text-2xl font-bold">{response.question}</h2>
      {response.explanation && (
        <p className="mt-3 max-w-2xl text-lg leading-relaxed">{response.explanation}</p>
      )}

      {response.rows.length > 0 && (
        <div className="mt-8">
          <ResultsTable
            columns={response.columns}
            rows={response.rows}
            truncated={response.truncated}
          />
        </div>
      )}

      <div className="mt-8">
        <SqlBlock sql={response.sql} />
      </div>

      <footer className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
        <span>Asked {time}</span>
        <span>Database time: {response.execution_ms} ms</span>
        {response.attempts > 1 && <span>The AI corrected its first query</span>}
        <button
          type="button"
          onClick={onAskAgain}
          className="font-medium text-teal underline underline-offset-4"
        >
          Ask again
        </button>
      </footer>
    </article>
  );
}
