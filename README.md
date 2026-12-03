# DukaanIQ AI

Your Shop. Your Numbers. Your Intelligence.

DukaanIQ AI is a local business ledger for small shops in Pakistan. Owners register a shop, keep products and customers, and can type a sale in Roman Urdu or English. The assistant extracts a transaction, shows an editable preview, and saves it only after confirmation. Dashboard totals, stock, udhaar, and reports are then calculated from those records.

Built for National Hackathon 2026 — AWS Student Builder Group COMSATS Sahiwal × ILC × Devsinc. No paid AI API is required.

## Run it locally

Use two terminals.

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
copy ..\.env.example .env
.\.venv\Scripts\python -m app.db.migrate
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

If `backend/.env` already exists, you can skip the copy. Set `JWT_SECRET` in that file if you want login to survive a restart. The API does not change the database schema on startup. `python -m app.db.migrate` creates or updates the local SQLite file.

- API: http://127.0.0.1:8000
- Health: http://127.0.0.1:8000/api/health
- Interactive docs: http://127.0.0.1:8000/docs

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

The Vite dev server proxies `/api` to the backend. Leave `VITE_API_URL` empty for that setup.

## Production

The live site is [https://dukaandiq-web.vercel.app](https://dukaandiq-web.vercel.app). Its API is [https://dukaaniq-api-live.vercel.app](https://dukaaniq-api-live.vercel.app). Both run on Vercel Hobby. The database is the existing Neon PostgreSQL branch. Local development keeps SQLite. AWS and Render are not used.

The API does not migrate or rewrite rows when it starts. Schema changes run only when you explicitly execute `python -m app.db.migrate`. A production write also requires `--approve-production`. The production branch has already been migrated. Do not run that command against it again unless you intend another schema change. Details are in [docs/deployment.md](docs/deployment.md).

API variable names: `APP_ENV`, `JWT_SECRET`, `DATABASE_URL`, `CORS_ORIGINS`, `AI_PROVIDER`, `APP_TIMEZONE`, `RATE_LIMIT_TRUST_PROXY`. Frontend variable name: `VITE_API_URL`. `JWT_SECRET` and `DATABASE_URL` are set on the API project in Vercel, not in the frontend project.

## Checks

```powershell
cd backend
.\.venv\Scripts\python -m pytest

cd frontend
npm run typecheck
npm test
npm run build
```

## Money rules

Amounts are integer paisa (Rs 1 = 100 paisa). Quantities are integer thousandths of a unit.

Estimated profit = sales revenue − cost of goods sold − operating expenses.

- A cash sale and a credit sale (goods given on udhaar) count as sales.
- Cost of goods uses the product's purchase price at the time of the sale, stored on the line.
- Operating expenses are expense entries such as a bijli bill.
- Inventory purchases increase stock. They are not expenses, and they are not subtracted again on top of cost of goods.
- Cash udhaar and repayments change the customer balance only. They are not sales.

Outstanding udhaar = credit given − repayments. Partial repayments are allowed and cannot exceed the open balance.

## AI behavior

The default provider is a local rule parser. It reads Roman Urdu and English examples such as:

- `Aaj 5 kilo cheeni 750 rupay ki biki aur 2 oil bottles 1200 rupay ki biki.`
- `Ali ne 2000 rupay udhaar liye.`
- `Shop ka bijli bill 3500 rupay pay kiya.`
- `20 oil bottles 9000 rupay mein purchase ki.`

If a price, quantity, or customer is missing, the assistant asks. It does not invent the missing figure. Business Insights answers are computed in the database layer; the wording only explains those figures.

Set `AI_PROVIDER=external` plus `AI_PROVIDER_URL` and `AI_PROVIDER_API_KEY` to try another parser. A response is kept only when every extracted quantity and amount already appears in the user's text. Otherwise the local parser is used. Explanations stay on local templates so a model cannot replace the figures.

## What is not connected

Local development uses SQLite. Production data stays in the existing Neon branch. Amazon RDS, S3, Cognito, App Runner, and Render are not connected. The local parser is the AI that runs unless you set an external provider.
