import SqlCode from "./SqlCode.jsx";

const EXAMPLE_ROWS = [
  ["Smart Watch", "₹7,23,173"],
  ["Running Shoes", "₹7,10,763"],
  ["Wireless Earbuds", "₹6,09,455"],
];

const STEPS = [
  ["You ask in English", "Your question goes to an AI together with the names of the tables and columns."],
  ["The AI writes SQL", "SQL is the language that databases understand. You always see the query it wrote."],
  ["The query is checked", "Only queries that read data can run. Anything that could change or delete data is refused."],
  ["You get the answer", "The result comes back as a table, with a short explanation in simple English."],
];

function Mark({ color, children }) {
  return <mark className={`${color} rounded-[3px] px-1 text-ink`}>{children}</mark>;
}

export default function LandingPage() {
  return (
    <div className="mx-auto max-w-6xl px-5 sm:px-8">
      <header className="flex items-center justify-between py-6">
        <p className="text-lg font-bold">Ask Your Database</p>
        <a
          href="https://github.com/sagarpandey20/ask-your-database"
          className="text-muted underline underline-offset-4 hover:text-ink"
        >
          Code on GitHub
        </a>
      </header>

      <main>
        <section className="pt-12 pb-16 sm:pt-20">
          <h1 className="max-w-3xl text-4xl leading-[1.08] font-bold tracking-tight sm:text-6xl">
            Ask a question. See the SQL. Get the answer.
          </h1>
          <p className="mt-6 max-w-xl text-lg text-muted">
            Explore a sample store’s sales, upload your own CSV or Excel file, or connect a
            PostgreSQL database. You do not need to know SQL.
          </p>
          <a
            href="#ask"
            className="mt-8 inline-block rounded-lg bg-teal px-6 py-3.5 text-lg font-medium text-white hover:bg-teal-dark"
          >
            Ask a question
          </a>
        </section>

        <section aria-label="Example" className="rounded-2xl bg-mist p-5 sm:p-10">
          <p className="text-2xl leading-snug font-medium sm:text-4xl">
            Show me the <Mark color="bg-mark-yellow">top 5</Mark>{" "}
            <Mark color="bg-mark-green">products</Mark> by{" "}
            <Mark color="bg-mark-coral">revenue</Mark>
          </p>

          <div className="mt-8 grid gap-8 lg:grid-cols-[3fr_2fr] lg:gap-12">
            <pre className="overflow-x-auto font-mono text-sm leading-7 sm:text-[15px]">
              <SqlCode sql="SELECT " />
              <Mark color="bg-mark-green">p.name</Mark>,{"\n  "}
              <Mark color="bg-mark-coral">SUM(oi.quantity * oi.unit_price)</Mark>
              <SqlCode
                sql={` AS total_revenue
FROM products AS p
JOIN order_items AS oi ON p.id = oi.product_id
JOIN orders AS o ON oi.order_id = o.id
WHERE o.status = 'completed'
GROUP BY p.id, p.name
ORDER BY total_revenue DESC
`}
              />
              <Mark color="bg-mark-yellow">LIMIT 5</Mark>
            </pre>

            <div>
              <table className="w-full">
                <tbody>
                  {EXAMPLE_ROWS.map(([name, revenue]) => (
                    <tr key={name} className="border-b border-line">
                      <td className="py-3">{name}</td>
                      <td className="py-3 text-right font-medium">{revenue}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-3 text-sm text-muted">
                First 3 of 5 rows, from the fictional sample store.
              </p>
            </div>
          </div>
        </section>

        <section className="py-20">
          <h2 className="text-3xl font-bold tracking-tight">What happens to your question</h2>
          <ol className="mt-8 grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(([title, text], index) => (
              <li key={title} className="border-t-2 border-ink pt-4">
                <h3 className="text-lg font-bold">
                  {index + 1}. {title}
                </h3>
                <p className="mt-2 text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>

      <footer className="border-t border-line py-8 text-muted">
        Built by Sagar Pandey. The customers and sales in the sample store are fictional.
      </footer>
    </div>
  );
}
