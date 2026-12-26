/** Saved queries run again on the current data, without using the AI. */
export default function SavedList({ saved, onRun, onRemove }) {
  if (saved.length === 0) return null;

  return (
    <section>
      <h2 className="font-bold">Saved</h2>
      <ul className="-mx-3 mt-2 max-h-60 overflow-y-auto">
        {saved.map((query) => (
          <li key={query.sql} className="flex items-start rounded-lg hover:bg-white">
            <button
              type="button"
              onClick={() => onRun(query)}
              className="min-w-0 grow py-2 pl-3 text-left"
            >
              {query.question}
            </button>
            <button
              type="button"
              onClick={() => onRemove(query)}
              aria-label={`Remove ${query.question}`}
              className="px-3 py-2 text-muted hover:text-alert"
            >
              ×
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
