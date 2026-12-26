import { useSchema } from "../hooks/useSchema.js";

export default function DatabasePanel() {
  const { tables, error, isWaking } = useSchema();

  return (
    <section>
      <h2 className="font-bold">Database</h2>
      {error && <p className="mt-2 text-alert">{error}</p>}
      {!error && !tables && (
        <p className="mt-2 text-muted">
          {isWaking
            ? "The server is waking up after a quiet period. This can take a minute."
            : "Connecting…"}
        </p>
      )}
      {tables && (
        <>
          <p className="mt-2 text-muted">
            Connected to the sample store. Read-only, so nothing can be changed.
          </p>
          <ul className="mt-3">
            {tables.map((table) => (
              <li key={table.name} className="border-t border-line">
                <details>
                  <summary className="cursor-pointer py-2.5 hover:text-teal">
                    {table.name}
                  </summary>
                  <ul className="pb-3 pl-5 text-sm text-muted">
                    {table.columns.map((column) => (
                      <li key={column.name} className="flex justify-between gap-3 py-0.5">
                        <span>{column.name}</span>
                        <span>{column.type.toLowerCase()}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
