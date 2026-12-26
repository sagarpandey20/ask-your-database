const SUGGESTIONS = [
  "Show me the top 5 products by revenue",
  "What was the total revenue last month?",
  "Which category makes the highest profit?",
  "Show monthly revenue for the last 12 months",
  "Which customers have placed the most orders?",
  "How many orders were paid with each payment method?",
];

export default function SuggestedQuestions({ onAsk }) {
  return (
    <section>
      <h2 className="font-bold">Try one of these</h2>
      <ul className="mt-3 grid gap-x-8 sm:grid-cols-2">
        {SUGGESTIONS.map((question) => (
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
    </section>
  );
}
