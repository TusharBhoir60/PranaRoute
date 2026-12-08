# PranaRoute Deployment Checklist

## Pre-Deployment Verification

### Code Quality
- [ ] All backend tests pass: `cd backend && pytest tests/ -q` (43 passed)
- [ ] All frontend tests pass: `cd apps/web && npm run test`
- [ ] Frontend build succeeds: `cd apps/web && npm run build`
- [ ] Lint clean: `cd backend && ruff check app/` and `cd apps/web && npm run lint`
- [ ] Type check clean: `cd apps/web && npx tsc --noEmit`
- [ ] Alembic migration check: `cd backend && alembic check`

### Security
- [ ] No real patient data patterns in codebase
- [ ] No secrets in Git history (trufflehog check)
- [ ] SECRET_KEY generated with `openssl rand -base64 32`
- [ ] SESSION_COOKIE_SECURE=true in production
- [ ] ALLOWED_ORIGINS restricted to production domains
- [ ] CORS configured correctly

### Database
- [ ] PostgreSQL 16 target confirmed
- [ ] Migrations applied: `alembic upgrade head`
- [ ] Connection pooler configured (Supabase pgbouncer on port 6543)
- [ ] Backup strategy documented

## Deployment Steps

### 1. Supabase PostgreSQL
- [ ] Create Supabase project
- [ ] Note project reference and database password
- [ ] Run migrations: `DATABASE_URL=... alembic upgrade head`
- [ ] Verify tables created: `incidents`, `requests`, `holds`, `rank_snapshots`, `events`, `outbox`, etc.

### 2. Render Backend
- [ ] Connect GitHub repo to Render
- [ ] Create Web Service from `deploy/render.yaml` or manual config
- [ ] Set environment variables (see `.env.example.backend`)
- [ ] Set `DATABASE_URL` from Supabase connection pooler
- [ ] Deploy and verify `/health` endpoint
- [ ] Verify WebSocket endpoint: `wss://pranaroute-api.onrender.com/ws/{incident_id}`

### 3. Vercel Frontend
- [ ] Connect GitHub repo to Vercel
- [ ] Configure build: `npm run build`, output: `dist`
- [ ] Set environment variables (see `.env.example.frontend`)
- [ ] Configure rewrites for API/WebSocket proxy (see `vercel.json`)
- [ ] Deploy and verify application loads

### 4. Integration Testing
- [ ] Login with demo accounts works
- [ ] Crew dashboard loads incidents from backend
- [ ] WebSocket connects and receives events
- [ ] Rank hospitals returns real data from backend
- [ ] Create request → hospital accept → hold created
- [ ] Alternate offer flow works
- [ ] Snapshot recovery works after disconnect
- [ ] Connection status indicator shows "Connected"

## Post-Deployment Verification

### Smoke Tests
- [ ] Health check: `GET https://pranaroute-api.onrender.com/health`
- [ ] Auth: `POST /api/v1/auth/login` with demo accounts
- [ ] Crew flow: create incident → rank → select → request
- [ ] Hospital flow: see request → accept → hold created
- [ ] WebSocket: connect → receive event notifications
- [ ] Snapshot: disconnect → reconnect → fetch snapshot

### Demo Accounts
- [ ] crew1 / demo123 (Crew)
- [ ] crew2 / demo123 (Crew)
- [ ] dispatch1 / demo123 (Dispatch)
- [ ] hospital1 / demo123 (Hospital - City Cardiac Center)
- [ ] hospital2 / demo123 (Hospital - Metro Heart Institute)
- [ ] admin / demo123 (Admin)

### Performance
- [ ] API response times < 500ms
- [ ] WebSocket connection < 2s
- [ ] Frontend load < 3s
- [ ] No memory leaks in outbox worker

## Rollback Procedures

### Backend (Render)
```bash
# 1. In Render dashboard, go to Deploys
# 2. Click "Rollback" on previous successful deploy
# OR
# 3. Revert commit on main branch and push:
git revert HEAD
git push origin main
# Render auto-deploys on push
```

### Frontend (Vercel)
```bash
# 1. In Vercel dashboard, go to Deployments
# 2. Click "..." on previous deployment → "Promote to Production"
# OR
# 2. Revert commit and push:
git revert HEAD
git push origin main
# Vercel auto-deploys on push
```

### Database (Supabase)
```bash
# If migration caused issues:
# 1. Restore from Supabase daily backup (paid plans)
# 2. Or run alembic downgrade:
cd backend
alembic downgrade -1  # or specific revision
```

### Full Rollback (via Revert PR)
```bash
# 1. Identify the last known good commit
git log --oneline -10

# 2. Create a revert commit (preferred over force-push)
git revert <bad-commit-hash>..HEAD
# Or revert a specific merge commit:
git revert -m 1 <merge-commit-hash>

# 3. Push the revert commit (triggers new deployment)
git push origin main

# 4. Both Render and Vercel will redeploy from the revert commit
# 5. Verify health checks pass
```

### Alternative: Provider-Supported Rollback
- **Render**: Dashboard → Deploys → "Rollback" on previous successful deploy
- **Vercel**: Dashboard → Deployments → "..." on previous deployment → "Promote to Production"
- **Supabase**: Restore from daily backup (paid plans) or run `alembic downgrade`

## Monitoring & Alerts

### Render
- [ ] Set up alert for deploy failures
- [ ] Set up alert for health check failures
- [ ] Monitor CPU/memory usage

### Vercel
- [ ] Enable Vercel Analytics
- [ ] Set up alert for build failures

### Supabase
- [ ] Monitor connection pool usage
- [ ] Set up alert for disk usage > 80%
- [ ] Enable Log Drains to external provider (optional)

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| WebSocket connection fails | Check `VITE_WS_BASE_URL` matches Render URL with `wss://` |
| CORS errors | Verify `ALLOWED_ORIGINS` includes Vercel domain |
| Database connection timeout | Use Supabase pooler port 6543, not direct 5432 |
| Migration fails | Check `alembic current` and `alembic history` |
| Session cookie not set | Ensure `SESSION_COOKIE_SECURE=true` only with HTTPS |

### Logs
- Render: Service logs in dashboard
- Vercel: Function logs in dashboard
- Supabase: Logs in Database > Logs

## Contacts

- Repository: https://github.com/TusharBhoir60/PranaRoute
- Render Dashboard: https://dashboard.render.com
- Vercel Dashboard: https://vercel.com/dashboard
- Supabase Dashboard: https://supabase.com/dashboard