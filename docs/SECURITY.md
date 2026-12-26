# Security

The AI is treated as **untrusted**. It can be wrong, and it can be tricked, so
nothing it writes is trusted until it has been checked.

## Layers

| Layer | What it does | Where |
|---|---|---|
| Prompt rules | Asks the AI to write only SELECT queries. Helpful, but not a security control | `prompts.py` |
| SQL validator | Parses the SQL and allows one SELECT, known functions and approved tables | `sql_validator.py` |
| Database permissions | `ayd_readonly` can only read approved tables and columns | `readonly_user.sql` |
| Uploaded files | Each file is a separate SQLite database, opened for reading only, where SQLite refuses every action except reading | `uploads.py` |
| Limits | 5 seconds per query, 200 rows, 10 questions per minute per visitor | several |

## Threats

| Threat | Protection |
|---|---|
| A question tells the AI to delete data | Validator, then database permissions |
| Reading system tables, files or private columns | Validator and database permissions |
| Several statements in one query | Validator |
| Very slow or very large queries | Timeout and row limit |
| Text stored in the database tricks the AI while it explains results | The explanation is only displayed, never executed |
| Using up the AI quota | Rate limit |
| A visitor tries to read another visitor's file | Separate databases, random secret keys, `ATTACH` is refused |
| A dangerous upload: huge, damaged or a zip bomb | Limits on size, unzipped size, rows and columns |
| SQL hidden in a column name | Names are reduced to letters, digits and `_` |
| Leaking passwords or keys | Kept in `.env`, hidden in logs, never sent to the browser |

## Known limits

- The AI can write a safe query that answers the wrong question. The SQL is
  always shown so that users can check it.
- A tricked AI could write a misleading explanation. The table shows the real data.
- Query results are sent to the AI provider to write explanations. Set
  `SHARE_RESULTS_WITH_LLM=false` in `.env` to turn this off.
- Uploaded files are deleted after 2 hours without use, after 24 hours in any
  case, and when the server restarts. Column names, short lists of values and
  results are sent to the AI provider, so private data should not be uploaded.
- There are no user accounts yet, and the rate limit is stored in memory.
