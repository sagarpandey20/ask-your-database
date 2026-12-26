import { useState } from "react";

import SqlCode from "./SqlCode.jsx";

const LINK = "font-medium text-teal underline underline-offset-4";

/** Shows the SQL. onRun runs an edited version and throws if it is refused. */
export default function SqlBlock({ sql, isEdited, onRun }) {
  const [draft, setDraft] = useState(null); // null means that we are not editing
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState(null);
  const [copyLabel, setCopyLabel] = useState("Copy");

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(sql);
      setCopyLabel("Copied");
    } catch {
      setCopyLabel("Could not copy");
    }
    setTimeout(() => setCopyLabel("Copy"), 2000);
  }

  async function handleRun() {
    setIsRunning(true);
    setError(null);
    try {
      await onRun(draft);
      setDraft(null);
    } catch (problem) {
      // Keep the draft, so that the user can fix it.
      if (problem.name !== "AbortError") setError(problem.message);
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <section className="rounded-xl bg-mist p-5">
      <div className="flex items-center gap-5">
        <h3 className="mr-auto font-bold">
          {isEdited ? "SQL edited by you" : "SQL written by the AI"}
        </h3>
        {draft === null && (
          <>
            <button type="button" onClick={() => setDraft(sql)} className={LINK}>
              Edit
            </button>
            <button type="button" onClick={handleCopy} className={LINK}>
              {copyLabel}
            </button>
          </>
        )}
      </div>

      {draft === null ? (
        <>
          <pre className="mt-3 overflow-x-auto font-mono text-sm leading-6" tabIndex={0}>
            <SqlCode sql={sql} />
          </pre>
          {!isEdited && (
            <p className="mt-4 text-sm text-muted">
              AI can misunderstand a question. Check that this query matches what you meant.
            </p>
          )}
        </>
      ) : (
        <>
          <textarea
            aria-label="Edit SQL"
            autoFocus
            spellCheck={false}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            rows={Math.min(20, draft.split("\n").length + 1)}
            className="mt-3 block w-full rounded-lg border border-ink bg-white p-3 font-mono text-sm leading-6"
          />
          {error && (
            <p role="alert" className="mt-3 text-alert">
              {error}
            </p>
          )}
          <div className="mt-4 flex items-center gap-5">
            <button
              type="button"
              onClick={handleRun}
              disabled={isRunning || draft.trim() === ""}
              className="rounded-lg bg-teal px-5 py-2 font-medium text-white hover:bg-teal-dark disabled:bg-line disabled:text-muted"
            >
              {isRunning ? "Running…" : "Run query"}
            </button>
            <button
              type="button"
              onClick={() => {
                setDraft(null);
                setError(null);
              }}
              className={LINK}
            >
              Stop editing
            </button>
          </div>
        </>
      )}
    </section>
  );
}
