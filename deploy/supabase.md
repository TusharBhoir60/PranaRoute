# Supabase connection settings

PranaRoute uses the prepared Mumbai project through its TLS Session pooler on port `5432`. FastAPI uses `postgresql+asyncpg` with `ssl=require`. The release operator runs Alembic with `postgresql+psycopg` and `sslmode=require`. See the [deployment guide](../docs/05-operations/DEPLOYMENT_GUIDE.md#supabase-postgresql-in-mumbai) for the environment templates and rollout procedure.
