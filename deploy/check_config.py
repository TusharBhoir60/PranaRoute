"""Check the deployment contracts without connecting to a provider."""

import json
import re
from pathlib import Path

import yaml
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / "deploy"
POLICY = {
    "REQUEST_TIMEOUT_SECONDS": "60",
    "HOLD_INITIAL_MIN_SECONDS": "1200",
    "HOLD_ETA_BUFFER_SECONDS": "600",
    "HOLD_MAX_SECONDS": "3600",
}

render = yaml.safe_load((DEPLOY / "render.yaml").read_text())["services"][0]
render_env = {item["key"]: item.get("value") for item in render["envVars"]}
compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
backend_template = dotenv_values(DEPLOY / ".env.example.backend")
for env in (render_env, compose["backend"]["environment"], backend_template):
    assert {key: env.get(key) for key in POLICY} == POLICY

assert render["region"] == "singapore"
assert render["plan"] == "free"
assert render["autoDeployTrigger"] == "off"
assert render["healthCheckPath"] == "/health"
assert render_env["PYTHON_VERSION"].startswith("3.12.")
assert render_env["DEMO_MODE"] == "true"
assert render_env["APP_ENV"] in ("staging", "production")
assert render_env["PUBLIC_DEMO_AUTH_ENABLED"] == "false"
assert render_env["PUBLIC_DEMO_MAX_INCIDENTS_PER_WORKSPACE"] == "25"
assert render_env["TRUST_PROXY_HEADERS"] == "true"
assert "TRUSTED_PROXY_CIDRS" in render_env
assert "DEMO_USER_PASSWORD" not in render_env and "DEMO_USER_PASSWORDS" not in render_env
assert render.get("rootDir", ".") == "."
assert "--workers 1" in render["startCommand"]
assert "redis" not in compose["backend"]["depends_on"]

vercel = json.loads((ROOT / "apps/web/vercel.json").read_text())
assert vercel["framework"] == "vite"
assert vercel["installCommand"] == "npm ci"
assert vercel["buildCommand"] == "npm run build"
assert vercel["outputDirectory"] == "dist"
assert vercel["git"]["deploymentEnabled"] is False
assert vercel["build"]["env"] == {
    "VITE_API_BASE_URL": "/api/v1",
    "VITE_FIXTURE_PREVIEW": "false",
    "VITE_SHOW_MODE_TOGGLE": "false",
    "VITE_DEMO_MODE": "true",
    "VITE_DISABLE_WEBSOCKET": "true",
}
assert not any("demo123" in str(value).lower() for value in vercel["build"]["env"].values())
api_route = next(
    route
    for route in vercel["routes"]
    if re.fullmatch(route["src"], "/api/v1/auth/me") and "dest" in route
)
assert api_route["env"] == ["PRANAROUTE_RENDER_ORIGIN"]
assert api_route["dest"] == "\u0024{PRANAROUTE_RENDER_ORIGIN}/api/v1/$1"
assert api_route["headers"]["Cache-Control"] == "no-store"
for page in ("login", "crew", "dispatch", "hospital", "admin", "unauthorized"):
    assert any(
        route.get("dest") == "/index.html" and re.fullmatch(route["src"], f"/{page}")
        for route in vercel["routes"]
    )
