# Testing

| What | Command | AI used | Database used |
|---|---|---|---|
| Backend | `cd backend && python -m pytest` | Fake | Real |
| Website | `cd frontend && npm test` | None | None |
| AI accuracy | `cd backend && python -m evaluation.run` | Real | Real |

The first two run on GitHub after every push.

**Why a fake AI?** Automatic tests must be free, fast and give the same result
every time. A real AI is none of these.

**Why a real database?** Permissions, timeouts and SQL errors are the things we
most need to check, and a fake database would not behave the same way.

**How is AI accuracy measured?** Fifteen questions each have a correct query,
written by hand. The evaluation compares the *data* returned by both queries, not
the SQL text, because the same answer can be written in many ways. Three of the
questions must be refused.
