# Architecture

DukaanIQ AI is a React client and a FastAPI service. Each user has one shop. Every product, customer, transaction, credit entry, stock movement, and conversation is stored with that shop's id, and queries filter on it.

## Layers

- `frontend/` renders the ledger and calls `/api`.
- `backend/app/api` validates HTTP input and returns JSON.
- `backend/app/services/accounting.py` is the only profit, sales, and udhaar math used by the dashboard, reports, and insights.
- `backend/app/services/ledger.py` posts a transaction and reverses stock and credit when it is edited or voided.
- `backend/app/ai` parses text. Providers live in `ai/providers`.

## Records

`User`, `Shop`, `Product`, `Customer`, `Transaction`, `TransactionItem`, `CreditEntry`, `StockMovement`, `Conversation`, `ConversationMessage`, `AISuggestion`.

Foreign keys are enforced in SQLite. A sale line snapshots `cost_paisa` so a later change to the product's purchase price does not rewrite history.

Stock cannot go below zero. Voiding a purchase that has already been sold is rejected. Deleting a transaction sets it to `void`, writes reversing stock movements, and voids its credit entries. The original lines stay so the history is still readable.

## Providers

| Concern | What runs now | Later replacement |
| --- | --- | --- |
| Database | SQLAlchemy URL, default SQLite file | Another `DATABASE_URL` |
| Authentication | PBKDF2-SHA256 passwords and local JWT | Another token issuer behind `LocalJwtProvider` |
| AI parse | Local rules, optional HTTP provider | `AI_PROVIDER=external` |
| Explanations | Templates filled with calculated strings | Still local, so numbers stay traceable |
| Files | `LocalFileStorage` interface, unused | Object storage if uploads are added |

Production hosting is Vercel Hobby for the site and the API, with the existing Neon database. The application does not call AWS, and it is not deployed on Render.

## Dates

Business "today" uses `APP_TIMEZONE`, default `Asia/Karachi`. On Windows the `tzdata` package supplies that zone. If the zone data is missing, the clock falls back to a fixed UTC+5 offset.

`kal` in the parser means yesterday. `parson` means two days ago. If the sentence has no date, the preview selects today and says so.
