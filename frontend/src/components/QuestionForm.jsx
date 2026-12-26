import { useState } from "react";

const MAX_LENGTH = 500;

/** Used for the main question and, in a smaller style, for follow-ups. */
export default function QuestionForm({
  onAsk,
  isLoading,
  id = "question",
  label = "What do you want to know?",
  placeholder = "For example, which city spends the most?",
  isSmall = false,
}) {
  const [text, setText] = useState("");
  const question = text.trim();
  const canAsk = question.length >= 3 && !isLoading;

  function handleSubmit(event) {
    event.preventDefault(); // Stop the browser from reloading the page.
    if (canAsk) onAsk(question);
  }

  function handleKeyDown(event) {
    // Enter sends the question. Shift + Enter starts a new line.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      handleSubmit(event);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label
        htmlFor={id}
        className={isSmall ? "font-bold" : "text-3xl font-bold tracking-tight sm:text-4xl"}
      >
        {label}
      </label>
      <div className={`${isSmall ? "mt-3 border" : "mt-5 border-2"} rounded-xl border-ink p-2 focus-within:border-teal sm:flex sm:items-end sm:gap-2`}>
        <textarea
          id={id}
          rows={isSmall ? 1 : 2}
          maxLength={MAX_LENGTH}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          className="block w-full resize-none bg-transparent p-3 text-lg outline-none placeholder:text-muted"
        />
        <button
          type="submit"
          disabled={!canAsk}
          className="w-full shrink-0 rounded-lg bg-teal px-6 py-3 font-medium text-white hover:bg-teal-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted sm:w-auto"
        >
          Ask
        </button>
      </div>
    </form>
  );
}
