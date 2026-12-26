import { downloadCsv } from "../lib/csv.js";
import QuestionForm from "./QuestionForm.jsx";
import ResultView from "./ResultView.jsx";
import SqlBlock from "./SqlBlock.jsx";

const BUTTON = "rounded-lg border border-ink px-4 py-2 font-medium hover:bg-mist";

export default function ResultPanel({
  entry,
  isSaved,
  onToggleSaved,
  onAskAgain,
  onFollowUp,
  onRunSql,
}) {
  const { response, askedAt, previous, source } = entry;
  const { question, sql, columns, rows } = response;

  return (
    <article>
      {previous && <p className="mb-1 text-muted">Follow-up to “{previous.question}”</p>}
      <h2 className="text-2xl font-bold">{question}</h2>
      {response.explanation && (
        <p className="mt-3 max-w-2xl text-lg leading-relaxed">{response.explanation}</p>
      )}
      {rows.length === 0 && !response.explanation && (
        <p className="mt-3 text-lg">No matching data was found.</p>
      )}

      {rows.length > 0 && (
        <div className="mt-8">
          <ResultView response={response} />
        </div>
      )}

      <div className="mt-6 flex flex-wrap gap-3">
        <button type="button" onClick={onToggleSaved} aria-pressed={isSaved} className={BUTTON}>
          {isSaved ? "Saved" : "Save query"}
        </button>
        {rows.length > 0 && (
          <button
            type="button"
            onClick={() => downloadCsv(question, columns, rows)}
            className={BUTTON}
          >
            Download CSV
          </button>
        )}
        <button type="button" onClick={onAskAgain} className={BUTTON}>
          Ask again
        </button>
      </div>

      <div className="mt-8">
        <SqlBlock
          sql={sql}
          isEdited={source === "edited"}
          onRun={(editedSql) => onRunSql(question, editedSql)}
        />
      </div>
      <p className="mt-3 text-sm text-muted">{describeRun(response, askedAt)}</p>

      <div className="mt-10">
        <QuestionForm
          id="follow-up"
          label="Ask a follow-up"
          placeholder="For example, only show orders from Pune"
          isSmall
          onAsk={(followUp) => onFollowUp(followUp, { question, sql })}
        />
      </div>
    </article>
  );
}

/** For example: "26 Dec, 4:10 pm. Answered in 2.1 seconds, of which the database took 4.2 ms." */
function describeRun({ total_ms, execution_ms, attempts }, askedAt) {
  const time = new Date(askedAt).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
  // Answers saved before total_ms existed do not have it.
  const duration = total_ms
    ? `Answered in ${(total_ms / 1000).toFixed(1)} seconds, of which the database took ${execution_ms} ms.`
    : `The database took ${execution_ms} ms.`;
  const correction = attempts > 1 ? " The AI corrected its first query." : "";
  return `${time}. ${duration}${correction}`;
}
