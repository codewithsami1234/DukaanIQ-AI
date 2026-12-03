# Deployment

The live application is:

| Part | Where | Address |
| --- | --- | --- |
| Frontend | Vercel Hobby project `dukaandiq-web` | `https://dukaandiq-web.vercel.app` |
| API | Vercel Hobby project `dukaaniq-api-live` | `https://dukaaniq-api-live.vercel.app` |
| Database | Existing Neon PostgreSQL branch | Set only in the API project's environment |

AWS and Render are not used. `backend/Dockerfile` can build a local container. It is not the production host.

An older API project may still answer at `https://dukaandiq-api.vercel.app`. The live frontend does not call it. Leave that project in place unless you decide to remove it yourself.

## Local development

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
copy ..\.env.example .env
.\.venv\Scripts\python -m app.db.migrate
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

Leave `VITE_API_URL` empty locally. Vite proxies `/api` to `http://127.0.0.1:8000`.

## Environment names

Copy `.env.example` for local SQLite. Do not put a real database password or JWT secret in a file that will be committed.

| Name | Where it belongs |
| --- | --- |
| `APP_ENV` | `development` locally. `production` on the API project. |
| `JWT_SECRET` | API only. At least 32 characters. Changing it signs everyone out. |
| `DATABASE_URL` | API only. Local SQLite, or the Neon URL with `sslmode=require`. |
| `CORS_ORIGINS` | API only. Production value is `https://dukaandiq-web.vercel.app`. |
| `AI_PROVIDER` | `local` unless you intentionally configure an external parser. |
| `APP_TIMEZONE` | `Asia/Karachi`. |
| `RATE_LIMIT_TRUST_PROXY` | `true` on Vercel. `false` locally. |
| `DEBUG` | `false` in production. |
| `VITE_API_URL` | Frontend build only. Production value is `https://dukaaniq-api-live.vercel.app`. |

The production process refuses to start if `JWT_SECRET` is short or a known placeholder, if `CORS_ORIGINS` is `*`, localhost, or not `https`, if `DATABASE_URL` is not PostgreSQL with SSL, or if `DEBUG` is enabled.

On Vercel the API uses one database connection per request. A long-running process uses the small pool from `DB_POOL_SIZE`.

## Migrations

`python -m app.db.migrate` is a command you run yourself. Application startup calls `prepare_runtime()`, which only runs `SELECT 1`. It does not import or call `apply_migrations`.

The production Neon branch has already been migrated. Do not run the write against it again unless you intend another schema change.

```powershell
cd backend
.\.venv\Scripts\python -m app.db.migrate --dry-run
.\.venv\Scripts\python -m app.db.migrate --verify
```

`--dry-run` and `--verify` do not write. They do connect to whatever `DATABASE_URL` is set, so point that variable at the database you mean to inspect.

A write against `APP_ENV=production` also requires `--approve-production`. Without that flag the command exits 2 before it writes. There is no automatic undo of a cost or history backfill. Restore a Neon branch or point-in-time copy taken before the write.

## Publish from this computer

GitHub is not required for the live sites. The deploy scripts do nothing when they are only opened or read.

`scripts\deploy-backend.ps1` prints the current Vercel API address and exits. It does not build an image, call AWS, call Vercel, run Git, or migrate.

`scripts\deploy-frontend.ps1` builds the frontend only after you execute it. It publishes to Vercel only after you type `YES`. It rejects localhost and non-HTTPS API origins. It does not run Git or migrations.

`scripts\check-deployment.ps1` sends read-only HTTP requests. Its default backend is `https://dukaaniq-api-live.vercel.app`.

```powershell
.\scripts\check-deployment.ps1
```

Production hides `/docs`, so HTTP 404 on that path is the expected result. `/api/health` and `/api/ready` should return 200.

To publish a new API build, from `backend`, with the Vercel CLI already logged in:

```powershell
vercel deploy --prod --yes --project dukaaniq-api-live
```

Run that only when you intend to replace the live API. Set secrets in the Vercel project settings. Do not pass the database URL on a command line that will be saved in shell history.

To publish the frontend, pass the real API origin:

```powershell
.\scripts\deploy-frontend.ps1 -ApiUrl "https://dukaaniq-api-live.vercel.app"
```

Decline the second prompt if you only wanted a local build.

## Rollback

In the Vercel dashboard, promote the previous production deployment for `dukaandiq-web` or `dukaaniq-api-live`. That does not change Neon. A database restore is a separate Neon operation and should be done only when you mean to replace shop data.

## Hobby limits

Vercel Hobby includes a monthly amount of function use and does not turn itself into a paid plan. If the included amount is used up, the project can be paused until the next period. The API can take a moment to answer after it has been idle.
