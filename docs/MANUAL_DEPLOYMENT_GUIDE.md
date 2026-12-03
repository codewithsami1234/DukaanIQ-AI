# Manual deployment guide

Production is already live. This guide matches that deployment. It does not create AWS or Render resources.

| Part | Address |
| --- | --- |
| Frontend | `https://dukaandiq-web.vercel.app` |
| API | `https://dukaaniq-api-live.vercel.app` |
| Database | Existing Neon PostgreSQL branch |

Both the site and the API are Vercel Hobby projects. Opening this file, or opening the scripts, does not deploy, migrate, or change Git history.

## Scripts

`scripts\deploy-backend.ps1` tells you the API is on Vercel and then exits. It does not call Docker, AWS, Vercel, Git, or `python -m app.db.migrate`.

`scripts\deploy-frontend.ps1` is the frontend publisher. You must execute it and pass `-ApiUrl`. It builds locally, checks that the bundle contains that host, and asks you to type `YES` before `vercel --prod`. Anything other than `YES` stops the script before Vercel is called. It does not run Git or migrations.

`scripts\check-deployment.ps1` only reads HTTP responses. The default backend is `https://dukaaniq-api-live.vercel.app`.

## Check the live site

```powershell
.\scripts\check-deployment.ps1
```

Expect:

- Frontend home and `/login` return 200.
- The frontend bundle contains `dukaaniq-api-live.vercel.app`.
- `GET /api/health` and `GET /api/ready` return 200 with the database ok.
- `GET /docs` returns 404, because production hides API documentation.
- A CORS preflight from `https://dukaandiq-web.vercel.app` is allowed.
- `GET /api/auth/me` without a token returns 401.

## Environment values

Use the names in `.env.example` and `frontend\.env.example`. Those files contain placeholders only.

On the API project, set `APP_ENV=production`, a unique `JWT_SECRET` of at least 32 characters, the Neon `DATABASE_URL` with `sslmode=require`, `CORS_ORIGINS=https://dukaandiq-web.vercel.app`, `AI_PROVIDER=local`, `APP_TIMEZONE=Asia/Karachi`, `RATE_LIMIT_TRUST_PROXY=true`, and `DEBUG=false`.

On the frontend project, `VITE_API_URL` is `https://dukaaniq-api-live.vercel.app` with no trailing slash. It is a public origin, not a secret. The database URL and JWT secret stay on the API project.

## Database

Startup does not migrate. The production branch has already been migrated. Do not run `python -m app.db.migrate` against it unless you intend another schema change. A production write requires `--approve-production`. Keep the untouched Neon backup branch `pre-migration-backup-20261203` until you no longer need it.

## Republish

API, only when you mean to replace it:

```powershell
cd backend
vercel deploy --prod --yes --project dukaaniq-api-live
```

Frontend, only after you type `YES` at the script prompt:

```powershell
.\scripts\deploy-frontend.ps1 -ApiUrl "https://dukaaniq-api-live.vercel.app"
```

If a publish is wrong, promote the previous production deployment in Vercel. That does not roll back Neon.

## What is not used

Do not create ECR, App Runner, S3, or any other AWS resource for this project. Do not deploy to Render. `backend\Dockerfile` is optional for a local container and is not the live API.
