import { useState } from "react";

const READ_ONLY_USER_SQL = `CREATE ROLE ask_reader LOGIN PASSWORD 'choose-a-long-password';
GRANT USAGE ON SCHEMA public TO ask_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ask_reader;`;

/** Asks for the address of a PostgreSQL database. */
export default function ConnectForm({ isLoading, onConnect, onCancel }) {
  const [address, setAddress] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    onConnect(address.trim());
  }

  return (
    <form onSubmit={handleSubmit} className="mt-6 rounded-xl bg-mist p-5">
      <label htmlFor="address" className="font-bold">
        PostgreSQL connection address
      </label>
      {/* type="password" hides the text, because it contains a password. */}
      <input
        id="address"
        type="password"
        autoComplete="off"
        spellCheck="false"
        maxLength={2000}
        value={address}
        onChange={(event) => setAddress(event.target.value)}
        placeholder="postgresql://user:password@host/database"
        className="mt-2 block w-full rounded-lg border border-ink bg-white p-3 placeholder:text-muted"
      />
      <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">
        <li>Providers such as Neon and Supabase show this address on their “Connect” page.</li>
        <li>The database must accept connections from the internet.</li>
        <li>
          Your password is never saved. The server keeps it in memory and forgets it after 30
          minutes without use, or when you disconnect.
        </li>
        <li>
          Table names, column names and results are sent to an AI service. Do not connect
          private or company data.
        </li>
      </ul>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer font-medium hover:text-teal">
          Safer: use a database user that can only read
        </summary>
        <p className="mt-2 text-muted">
          Every query runs in read-only mode, but a limited user is an extra lock. Run this in
          your database, then use the new name and password in the address.
        </p>
        <pre className="mt-2 overflow-x-auto rounded-lg bg-white p-3 font-mono">
          {READ_ONLY_USER_SQL}
        </pre>
      </details>
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={!address.trim() || isLoading}
          className="rounded-lg bg-teal px-5 py-2 font-medium text-white hover:bg-teal-dark disabled:bg-line disabled:text-muted"
        >
          {isLoading ? "Connecting…" : "Connect"}
        </button>
        <button
          type="button"
          onClick={onCancel}
          disabled={isLoading}
          className="rounded-lg px-4 py-2 font-medium hover:text-teal"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
