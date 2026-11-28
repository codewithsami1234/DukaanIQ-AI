# API

Base URL: `http://127.0.0.1:8000`

Send `Authorization: Bearer <token>` on every route except register, login, and health.

Money fields are integers in paisa. Quantity fields are integers in thousandths of the product unit (`5 kg` is `5000`).

## Auth

- `POST /api/auth/register` — email, password (min 8), shop_name, owner_name, phone, category, currency `PKR`. Creates the shop and returns the user and shop. It does not return a token. Sign in with `POST /api/auth/login`.
- `POST /api/auth/login`
- `GET /api/auth/me`
- `PATCH /api/auth/shop`

## Shop operations

- `GET /api/dashboard/summary?as_of=YYYY-MM-DD`
- `POST /api/transactions` and `GET /api/transactions?page&page_size&type&status&q&date_from&date_to`
- `GET /api/transactions/{id}`
- `PATCH /api/transactions/{id}`
- `DELETE /api/transactions/{id}` voids the row and reverses stock and udhaar
- `POST /api/products`, `GET /api/products?q&low_stock`, `GET /api/products/{id}`, `PATCH /api/products/{id}`, `DELETE /api/products/{id}`
- `GET /api/products/{id}/movements`
- `POST /api/customers`, `GET /api/customers`, `GET /api/customers/{id}`, `PATCH /api/customers/{id}`, `DELETE /api/customers/{id}`
- `GET /api/customers/{id}/ledger`
- `POST /api/credits` with `direction` `given` or `repayment`
- `GET /api/credits`

## Reports and assistant

- `GET /api/reports/daily?day=YYYY-MM-DD&format=json|csv|pdf`
- `GET /api/reports/weekly?day=YYYY-MM-DD&format=json|csv|pdf` — seven days ending on that date
- `GET /api/reports/monthly?month=YYYY-MM&format=json|csv|pdf`
- `POST /api/ai/parse` body `{ "text", "conversation_id" }` — does not create a transaction
- `POST /api/ai/ask` body `{ "question", "conversation_id" }`
- `POST /api/ai/suggestions/{id}/discard`
- `GET /api/health`

A parsed sale is saved by posting the edited preview to `POST /api/transactions` with `suggestion_id`. The server recomputes the total from the lines. A suggestion can be confirmed once.

## Status codes

`201` created, `200` read or updated, `401` missing or bad token, `404` another shop's record or a missing row, `409` duplicate email, duplicate product name, or a suggestion already used, `422` invalid body, `400` business rule such as insufficient stock.
