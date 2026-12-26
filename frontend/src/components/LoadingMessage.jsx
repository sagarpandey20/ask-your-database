import { useEffect, useState } from "react";

const SLOW_AFTER_MS = 10_000;

export default function LoadingMessage({ question, onCancel }) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <section>
      <h2 className="text-2xl font-bold">{question}</h2>
      <div className="mt-5 flex items-center gap-3 text-muted">
        <span
          aria-hidden="true"
          className="size-5 shrink-0 animate-spin rounded-full border-[3px] border-line border-t-teal motion-reduce:animate-none"
        />
        <p>
          {isSlow
            ? "The AI is slower than usual. You can keep waiting or cancel."
            : "Writing the query and finding your answer."}
        </p>
        <button
          type="button"
          onClick={onCancel}
          className="font-medium text-teal underline underline-offset-4"
        >
          Cancel
        </button>
      </div>
    </section>
  );
}
