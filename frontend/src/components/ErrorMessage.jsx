export default function ErrorMessage({ question, message, onRetry }) {
  return (
    <section>
      <h2 className="text-2xl font-bold">{question}</h2>
      <div className="mt-5 border-l-4 border-alert pl-5">
        <p className="font-bold text-alert">No answer this time</p>
        <p className="mt-1">{message}</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg border border-ink px-4 py-2 font-medium hover:bg-mist"
        >
          Try again
        </button>
      </div>
    </section>
  );
}
