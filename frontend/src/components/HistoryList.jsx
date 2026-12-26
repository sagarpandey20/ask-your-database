export default function HistoryList({ history, selectedId, onSelect, onClear, isStored }) {
  return (
    <section>
      <div className="flex items-baseline justify-between">
        <h2 className="font-bold">Your questions</h2>
        {history.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            className="text-sm text-muted underline underline-offset-4 hover:text-ink"
          >
            Clear
          </button>
        )}
      </div>

      {history.length === 0 ? (
        <p className="mt-2 text-muted">
          {isStored
            ? "Answers you get are saved here, in this browser."
            : "Answers about your data stay here until you refresh or leave the page."}
        </p>
      ) : (
        <ul className="mt-2 -mx-3 max-h-80 overflow-y-auto">
          {history.map(({ id, response }) => (
            <li key={id}>
              <button
                type="button"
                onClick={() => onSelect(id)}
                aria-current={id === selectedId ? "true" : undefined}
                className="w-full rounded-lg px-3 py-2 text-left hover:bg-white aria-[current]:bg-white aria-[current]:font-medium"
              >
                {response.question}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
