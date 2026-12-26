import { useSchema } from "../hooks/useSchema.js";

// Simple words for the types of an uploaded file.
const TYPE_NAMES = {
  INTEGER: "whole number",
  REAL: "number",
  TIMESTAMP: "date and time",
};

const HEADINGS = { file: "Your file", database: "Your database" };

export default function DatabasePanel({ ownData }) {
  const { tables, error, isWaking } = useSchema(ownData?.key);

  return (
    <section>
      <h2 className="font-bold">{HEADINGS[ownData?.kind] ?? "Database"}</h2>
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
            {ownData
              ? "Open a table to see its columns and their types."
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
                        <span>{(ownData?.kind === "file" && TYPE_NAMES[column.type]) || column.type.toLowerCase()}</span>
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
