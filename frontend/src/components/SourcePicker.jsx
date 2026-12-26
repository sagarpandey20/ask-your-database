import { useRef, useState } from "react";

import ConnectForm from "./ConnectForm.jsx";

const BUTTON =
  "rounded-lg border border-ink px-4 py-2 font-medium hover:bg-mist disabled:border-line disabled:text-muted";

/** Shows which data is used, and lets visitors switch to their own. */
export default function SourcePicker({ ownData, isLoading, error, onUpload, onConnect, onRemove }) {
  const input = useRef(null);
  const [isConnecting, setIsConnecting] = useState(false);

  function handleFile(event) {
    const [file] = event.target.files;
    event.target.value = ""; // So that choosing the same file again also works.
    if (file) onUpload(file);
  }

  async function handleConnect(address) {
    if (await onConnect(address)) setIsConnecting(false);
  }

  return (
    <section aria-label="Data" className="mb-10 border-b border-line pb-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="min-w-0 break-words">
          Asking about <strong>{ownData ? ownData.name : "the sample store"}</strong>
        </p>

        {ownData ? (
          <button type="button" onClick={onRemove} disabled={isLoading} className={BUTTON}>
            {ownData.kind === "file" ? "Delete file" : "Disconnect"}
          </button>
        ) : (
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => input.current.click()}
              disabled={isLoading}
              className={BUTTON}
            >
              {isLoading && !isConnecting ? "Uploading…" : "Use your own file"}
            </button>
            <button
              type="button"
              onClick={() => setIsConnecting(true)}
              disabled={isLoading || isConnecting}
              className={BUTTON}
            >
              Connect a database
            </button>
            <input
              ref={input}
              type="file"
              accept=".csv,.tsv,.txt,.xlsx"
              onChange={handleFile}
              aria-label="Choose a CSV or Excel file"
              className="hidden"
            />
          </div>
        )}
      </div>

      <p className="mt-3 max-w-2xl text-sm text-muted">{getNote(ownData)}</p>

      {isConnecting && !ownData && (
        <ConnectForm
          isLoading={isLoading}
          onConnect={handleConnect}
          onCancel={() => setIsConnecting(false)}
        />
      )}
      {error && (
        <p role="alert" className="mt-3 text-alert">
          {error}
        </p>
      )}
    </section>
  );
}

function getNote(ownData) {
  if (ownData?.kind === "database") {
    return "Every query is read-only. The server forgets your password after 30 minutes without use, or earlier if it restarts.";
  }
  return "Files can be CSV or Excel, up to 4 MB. Column names, some values and results are sent to an AI service, so do not upload private or company data. Your file is deleted after 2 hours without use, or earlier if the server restarts.";
}
