# Production deployment

The Neon project is linked from this directory. Local development stays on SQLite. Render and Vercel have not been deployed.

`neon deploy` writes the Postgres settings into `.env.local` at the project root. That file is gitignored. The API reads `DATABASE_URL` from the process environment. Do not copy it into frontend code or into `backend/.env`, which stays on SQLite for local development.

## Architecture

| Piece | Host | What it runs |
| --- | --- | --- |
| Frontend | Vercel | The Vite build in `frontend/dist` |
| API | Render | FastAPI from `backend/` |
| Database | Neon | PostgreSQL. The API reads `DATABASE_URL`. |
| Local demo | Your machine | SQLite file `backend/dukaaniq.db` when `APP_ENV` is not `production` |

Startup calls `create_all`, which adds missing tables only. It does not drop tables, seed a demo shop, or rewrite rows.

A Neon URL that starts with `postgresql://` or `postgres://` is loaded with the psycopg driver. In production, `sslmode=require` is added when the URL does not already have it.

## Environment variables

Set these on Render. Use placeholders until you paste the real Neon string into Render's secret field. Do not commit that string.

| Name | Production value |
| --- | --- |
| `APP_ENV` | `production` |
| `JWT_SECRET` | A unique random string, at least 32 characters. Render can generate it. |
| `DATABASE_URL` | `postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require` |
| `CORS_ORIGINS` | `https://YOUR-APP.vercel.app` with no trailing slash and no `*` |
| `AI_PROVIDER` | `local` |
| `APP_TIMEZONE` | `Asia/Karachi` |

The API refuses to start in production if the secret is missing or is a known placeholder, if CORS is `*`, localhost, or not `https`, or if the database URL is not PostgreSQL.

Set this on Vercel before the build. It is the only frontend setting, and it is not a secret:

| Name | Value |
| --- | --- |
| `VITE_API_URL` | `https://YOUR-API.onrender.com` with no trailing slash |

Leave `VITE_API_URL` empty for `npm run dev`. The dev server proxies `/api` to `http://127.0.0.1:8000`.

## Steps to deploy

1. In Neon, create a Postgres database. Copy the connection string. Do not run it against the local SQLite file.
2. In Render, create a Python web service from this repo with root directory `backend`, build command `pip install -r requirements.txt`, and start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Health check path: `/api/health`. `render.yaml` describes the same service.
3. Set the Render variables in the table above. Paste the Neon string only into `DATABASE_URL`.
4. Deploy the API. The first boot creates empty tables. It does not copy your local shop.
5. In Vercel, import the repo, set the root directory to `frontend`, and set `VITE_API_URL` to the Render URL. `frontend/vercel.json` builds the Vite app and rewrites client routes to `index.html`.
6. Put that Vercel origin into Render `CORS_ORIGINS` and redeploy the API if the origin was not known yet.
7. Run the smoke test below on the public URLs. Register a new shop there. Do not expect the local Noor General Store data to be present.

## Smoke test

- `GET /api/health` returns `status: ok` and `database: ok`.
- The Vercel site loads `/login` and `/register` without calling `localhost`.
- Register a new shop. The response has no access token, and the browser lands on Sign in.
- The same email and password sign in, then the dashboard opens.
- A wrong password stays on Sign in.
- Opening `/` in a private window sends you to Sign in.
- `GET /api/auth/me` without a token returns 401.
- Extract `Aaj 5 kilo cheeni 750 rupay ki biki.` and confirm it. Sales and stock change only after confirm.
- Redeploy the API. The shop you just created is still there.
- The browser network panel shows the API host from `VITE_API_URL`, and no database password or `JWT_SECRET`.
