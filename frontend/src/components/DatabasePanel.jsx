import { useSchema } from "../hooks/useSchema.js";

// Simple words for the types of an uploaded file.
const TYPE_NAMES = {
  INTEGER: "whole number",
  REAL: "number",
  TIMESTAMP: "date and time",
};

export default function DatabasePanel({ upload }) {
  const { tables, error, isWaking } = useSchema(upload?.key);

  return (
    <section>
      <h2 className="font-bold">{upload ? "Your file" : "Database"}</h2>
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
            {upload
              ? "Open a table to check how each column was understood."
              : "Connected to the sample store. Read-only, so nothing can be changed."}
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
                      <li key={column.name} title={column.description} className="flex justify-between gap-3 py-0.5">
                        <span>{column.name}</span>
                        <span>{(upload && TYPE_NAMES[column.type]) || column.type.toLowerCase()}</span>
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
