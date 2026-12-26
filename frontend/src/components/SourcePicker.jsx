import { useRef } from "react";

const BUTTON = "rounded-lg border border-ink px-4 py-2 font-medium hover:bg-mist disabled:border-line disabled:text-muted";

/** Shows which data is used, and lets visitors switch to their own file. */
export default function SourcePicker({ upload, isUploading, error, onUpload, onRemove }) {
  const input = useRef(null);

  function handleChange(event) {
    const [file] = event.target.files;
    event.target.value = ""; // So that choosing the same file again also works.
    if (file) onUpload(file);
  }

  return (
    <section aria-label="Data" className="mb-10 border-b border-line pb-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="min-w-0 break-words">
          Asking about{" "}
          <strong>{upload ? upload.file_name : "the sample store"}</strong>
        </p>
        <div className="flex flex-wrap gap-3">
          {upload && (
            <button type="button" onClick={onRemove} disabled={isUploading} className={BUTTON}>
              Delete file and use sample
            </button>
          )}
          <button
            type="button"
            onClick={() => input.current.click()}
            disabled={isUploading}
            className={BUTTON}
          >
            {isUploading ? "Uploading…" : upload ? "Change file" : "Use your own file"}
          </button>
          <input
            ref={input}
            type="file"
            accept=".csv,.tsv,.txt,.xlsx"
            onChange={handleChange}
            aria-label="Choose a CSV or Excel file"
            className="hidden"
          />
        </div>
      </div>
      <p className="mt-3 max-w-2xl text-sm text-muted">
        CSV or Excel, up to 4 MB. Column names, some values and results are sent to an AI
        service, so do not upload private or company data. Your file is deleted after 2 hours
        without use, or earlier if the server restarts.
      </p>
      {error && (
        <p role="alert" className="mt-3 text-alert">
          {error}
        </p>
      )}
    </section>
  );
}
