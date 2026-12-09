# PranaRoute local development environment

Use Python 3.12, PostgreSQL 16, Node 20, npm, and Docker Compose v2. The default Compose stack binds the Vite frontend on `localhost:5173`, FastAPI on `localhost:8000`, and PostgreSQL on `localhost:5433`. Redis is optional. Every database mentioned below contains synthetic data only. [Compose startup and deployment](../05-operations/DEPLOYMENT_GUIDE.md)

## Start and seed a local demo

From the repository root, start PostgreSQL and build the images before running the one-time migration and seed commands.

```sh
docker compose config --quiet
docker compose up -d --wait db
docker compose build backend web
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm backend python -m app.cli.seed
docker compose up -d --wait backend web
```

The backend image contains the tracked synthetic data. Running the seed again fills missing fixture rows without refreshing old observations or overwriting existing capacity. Start a separate Compose project with distinct loopback ports when you need a fresh scenario. See [`deploy/.env.example.backend`](../../deploy/.env.example.backend) for standalone backend configuration and [`deploy/.env.example.frontend`](../../deploy/.env.example.frontend) for the Vite settings.

## Backend tests on disposable PostgreSQL

From the repository root, create a dedicated database once. Reuse it only for Pytest. The fixture resets that database's public schema on each run and enforces `APP_ENV=test` plus matching local URLs and a database name ending in `_test`.

```sh
docker compose exec db createdb -U pranaroute pranaroute_backend_test
cd backend
python -m pip install -r requirements.txt
APP_ENV=test \
  TEST_DATABASE_URL=postgresql+asyncpg://pranaroute:pranaroute@localhost:5433/pranaroute_backend_test \
  TEST_DATABASE_URL_SYNC=postgresql+psycopg://pranaroute:pranaroute@localhost:5433/pranaroute_backend_test \
  python -m pytest -q
```

The URLs above contain the local Compose-only credentials. Confirm the test database target whenever the port or project changes. Hosted or standing demo databases have a separate runtime configuration and are outside the Pytest reset scope.

## Frontend checks and browser acceptance

```sh
cd apps/web
npm ci
npm run lint
npx tsc --noEmit
npx vitest run
npm run build
npx playwright install chromium
npx playwright test
```

Use a separate freshly migrated and seeded database for browser acceptance. Start its FastAPI server before running Playwright. The browser suite exercises the real API through the Vite proxy with fixture preview disabled. It creates its own workflow records and uses synthetic accounts. The CI Browser Acceptance job provisions the API and PostgreSQL service and saves failure diagnostics. [Verification runbook](../05-operations/DEPLOYMENT_GUIDE.md#verification)
