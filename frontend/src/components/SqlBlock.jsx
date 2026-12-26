import { useState } from "react";

import SqlCode from "./SqlCode.jsx";

export default function SqlBlock({ sql }) {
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

  return (
    <section className="rounded-xl bg-mist p-5">
      <div className="flex items-center justify-between">
        <h3 className="font-bold">SQL written by the AI</h3>
        <button
          type="button"
          onClick={handleCopy}
          className="font-medium text-teal underline underline-offset-4"
        >
          {copyLabel}
        </button>
      </div>
      <pre className="mt-3 overflow-x-auto font-mono text-sm leading-6" tabIndex={0}>
        <SqlCode sql={sql} />
      </pre>
      <p className="mt-4 text-sm text-muted">
        AI can misunderstand a question. Check that this query matches what you meant.
      </p>
    </section>
  );
}
