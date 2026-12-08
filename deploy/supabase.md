# Supabase Setup for PranaRoute

## Project Creation

1. Create a new Supabase project at https://supabase.com/dashboard
2. Note the project reference ID (e.g., `abcdefghijklmnop`)
3. Set database password (store securely)

## Database Configuration

### Connection Strings

**PostgreSQL (for backend):**
```
postgresql://postgres.[project-ref]:[password]@aws-0-[region].pooler.supabase.com:5432/postgres
```

**Connection Pooler (for backend - recommended):**
```
postgresql://postgres.[project-ref]:[password]@aws-0-[region].pooler.supabase.com:6543/postgres?pgbouncer=true
```

### Environment Variables for Render

```bash
# In Render dashboard, set these env vars:
DATABASE_URL=postgresql://postgres.[project-ref]:[password]@aws-0-[region].pooler.supabase.com:6543/postgres?pgbouncer=true
# Or for direct connection:
# DATABASE_URL=postgresql://postgres.[project-ref]:[password]@db.[project-ref].supabase.co:5432/postgres

SECRET_KEY=<generate-with-openssl-rand-base64-32>
DEMO_MODE=true
APP_ENV=production
SESSION_COOKIE_NAME=pranaroute_session
SESSION_MAX_AGE_SECONDS=28800
ALLOWED_ORIGINS=https://pranaroute.vercel.app
REQUEST_TIMEOUT_SECONDS=60
HOLD_INITIAL_MIN_SECONDS=120
HOLD_ETA_BUFFER_SECONDS=300
HOLD_MAX_SECONDS=3600
```

## Database Setup

After project creation, run migrations:

```bash
# Local setup with Supabase DATABASE_URL
export DATABASE_URL="postgresql://..."
cd backend
alembic upgrade head
```

## Row Level Security (Optional for Demo)

Since this is a synthetic demo with no real patient data, RLS is not strictly required. However, for production readiness:

```sql
-- Enable RLS on tables
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE holds ENABLE ROW LEVEL SECURITY;
-- ... etc

-- Create policies based on user roles
-- (Implementation depends on auth integration with Supabase Auth)
```

## Supabase Auth (Future)

For production, consider migrating from custom JWT to Supabase Auth:
- Email/password authentication
- OAuth providers
- Row-level security integration
- Session management

## Monitoring

- Enable Logs in Supabase Dashboard
- Set up alerts for connection pool usage
- Monitor database size (free tier: 500MB)

## Backup

- Supabase provides daily backups on paid plans
- For free tier, consider pg_dump cron job to external storage