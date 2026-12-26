import { useState } from "react";

import { getSuggestions } from "../lib/api.js";
import { makeStarters } from "../lib/starters.js";

// Shown first, because they are instant and use none of the AI quota.
const STARTERS = [
  "Show me the top 5 products by revenue",
  "What was the total revenue last month?",
  "Which category makes the highest profit?",
  "Show monthly revenue for the last 12 months",
  "Which customers have placed the most orders?",
  "How many orders were paid with each payment method?",
];

export default function SuggestedQuestions({ onAsk, ownData }) {
  const [questions, setQuestions] = useState(() =>
    ownData ? makeStarters(ownData.tables) : STARTERS,
  );
  const [status, setStatus] = useState("ready"); // ready, loading or an error message

  async function handleSuggest() {
    setStatus("loading");
    try {
      setQuestions((await getSuggestions(ownData?.key)).questions);
      setStatus("ready");
    } catch (error) {
      setStatus(error.message);
    }
  }

  return (
    <section>
      <h2 className="font-bold">Try one of these</h2>
      <ul className="mt-3 grid gap-x-8 sm:grid-cols-2">
        {questions.map((question) => (
          <li key={question} className="border-b border-line">
            <button
              type="button"
              onClick={() => onAsk(question)}
              className="w-full py-3.5 text-left text-teal hover:underline hover:underline-offset-4"
            >
              {question}
            </button>
          </li>
        ))}
      </ul>
      <button
        type="button"
        onClick={handleSuggest}
        disabled={status === "loading"}
        className="mt-5 rounded-lg border border-ink px-4 py-2 font-medium hover:bg-mist disabled:text-muted"
      >
        {status === "loading" ? "Looking at the data…" : "Suggest more questions"}
      </button>
      {status !== "ready" && status !== "loading" && (
        <p className="mt-2 text-alert">{status}</p>
      )}
    </section>
  );
}
