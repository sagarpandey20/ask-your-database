# Ask Your Database

Ask questions about a database in plain English. The app writes the SQL, checks that it is safe, runs it, and shows the answer as a chart, a table and a short explanation.

**[Try the live demo](https://ask-your-database-virid.vercel.app)**. The free server sleeps when nobody is using it, so the first visit can take about a minute.

[![Tests](https://github.com/sagarpandey20/ask-your-database/actions/workflows/tests.yml/badge.svg)](https://github.com/sagarpandey20/ask-your-database/actions/workflows/tests.yml)

![Monthly revenue shown as a chart, with an explanation](docs/images/answer.jpg)

## What it does

- Turns English questions into PostgreSQL queries, using the real database schema
- Answers questions about your own CSV or Excel file, which is deleted after a short time
- Connects to your own PostgreSQL database, in read-only mode and without saving the password
- Always shows the SQL, which you can edit and run again
- Picks a suitable chart, or a table when no chart fits
- Understands follow-up questions, such as "only in Pune"
- Saves queries and exports results to CSV

## How it works

```mermaid
flowchart LR
    A[React website] -->|question| B[FastAPI backend]
    B -->|question and schema| C[LLM]
    C -->|SQL| D[SQL validator]
    D -->|approved SQL| E[(PostgreSQL<br/>read-only user)]
    E -->|rows| B
    B -->|answer| A
    D -.->|one correction| C
```

The LLM never connects to the database. It only returns text, and the backend decides whether that text may run.

## Security

The AI is treated as untrusted. A query must pass two independent checks:

1. **SQL validator:** `sqlglot` parses the query. Only a single `SELECT`, on approved tables and with known functions, is accepted.
2. **Database permissions:** the backend connects as a user that can only read approved columns. Customer emails are not readable at all.

Each uploaded file becomes its own temporary SQLite database, so a query about one file cannot reach another. SQLite itself refuses everything except reading.

When a visitor connects their own database, private network addresses are refused and every transaction is read-only, even for an administrator.

There are also limits on query time, rows and questions per minute. See [docs/SECURITY.md](docs/SECURITY.md) for the threats and the known limits.

## Testing

- **273 backend tests** with a real PostgreSQL database and a fake AI, including attacks that assume the AI has been completely tricked
- **36 website tests**
- **AI evaluation:** 15 questions with hand-written correct queries. `gemini-3.5-flash-lite` answered all 15 correctly in one run on 26 December 2026. This is a small set of clear questions, so it is not a general accuracy claim.

Backend and website tests run on every push. See [docs/TESTING.md](docs/TESTING.md).

## Built with

| Part | Technology |
|---|---|
| Website | React, Vite, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, SQLAlchemy, sqlglot |
| Database | PostgreSQL, and SQLite for uploaded files |
| AI | Gemini, through an OpenAI-compatible API. The provider can be changed in `.env` |
| Hosting | Vercel, Render and Neon |

## Run it on your computer

You need Docker, Python 3.13, Node.js and an API key from an OpenAI-compatible provider.

```bash
git clone https://github.com/sagarpandey20/ask-your-database.git
cd ask-your-database
cp .env.example .env        # Then fill in your own passwords and API key
```

Create the database:

```bash
docker compose up -d --wait
source ./.env
docker compose exec -T db psql -U ayd_admin -d ecommerce < database/schema.sql
docker compose exec -T db psql -U ayd_admin -d ecommerce < database/seed.sql
docker compose exec -T db psql -U ayd_admin -d ecommerce -v readonly_password="$READONLY_PASSWORD" < database/readonly_user.sql
```

Start the backend:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -c constraints.txt
uvicorn app.main:app --reload --reload-dir app
```

Start the website in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Limits and next steps

- The AI can misunderstand a question and write a safe query that answers something else. That is why the SQL is always shown.
- Uploads are limited to 4 MB. Files and connections disappear when the free server restarts.
- The sample data is dated relative to the day it was loaded, so `seed.sql` has to be run again from time to time.
- The evaluation only covers the sample store, not visitors' own data, and needs harder and more ambiguous questions.
