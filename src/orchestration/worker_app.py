"""
Cloud Run HTTP worker (`src/orchestration/worker_app.py`): the `nba-worker` container's entrypoint.

Cloud Run routes requests to a process listening on `$PORT`. The image used to start the migration CLI's
`--help` and exit, so the service answered none of the endpoints Terraform configures. This module serves:

  - `GET /healthz` (and `/`): liveness.
  - `POST /tasks/daily-discovery` (Cloud Scheduler): reads the NBA slate of today and tomorrow (US
    Eastern dates) from ESPN and plans the per-game Cloud Tasks windows (`plan_game_tasks`). The tasks
    are only created when `NBA_TASKS_DISPATCH_ENABLED=true` and the queue settings are present;
    otherwise the plan is returned as a dry run.
  - `POST /tasks/window/<name>` (Cloud Tasks) and `POST /tasks/nightly-settlement` /
    `POST /tasks/weekly-retrain` (Cloud Scheduler): Phase 0 is shadow mode, so these validate the request,
    log it and answer `202 ACCEPTED_SHADOW_NOT_EXECUTED`. The paper-trading cycles still run in GitHub
    Actions against the state-live database. A 2xx answer keeps Cloud Tasks from retrying a window it
    will not execute.

Authentication is Cloud Run's: the service only grants `roles/run.invoker` to the scheduler service
account, so unauthenticated requests never reach this process. Paper trading only (`SIMULATION_ONLY`).
Standard library only, so the CI environment can import and test it without the GCP extras.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from typing import Any
from zoneinfo import ZoneInfo

from src.orchestration.cloud_tasks_scheduler import NBA_GAME_WINDOWS, dispatch_cloud_tasks, plan_game_tasks

logger = logging.getLogger("nba_worker")

SCHEDULE_TZ = ZoneInfo("America/New_York")
MAX_BODY_BYTES = 64 * 1024
SHADOW_STATUS = "ACCEPTED_SHADOW_NOT_EXECUTED"

DISCOVERY_PATH = "/tasks/daily-discovery"
SHADOW_CYCLE_PATHS: dict[str, str] = {
    "/tasks/nightly-settlement": "nightly_settlement",
    "/tasks/weekly-retrain": "weekly_gpu_retrain",
}
WINDOW_PATHS: dict[str, str] = {spec.endpoint_path: spec.name for spec in NBA_GAME_WINDOWS}

GamesFetcher = Callable[[str], list[dict[str, Any]]]
Response = tuple[int, dict[str, Any]]


def fetch_espn_slate(date_str: str) -> list[dict[str, Any]]:
    """Games of one US Eastern date from ESPN's public scoreboard (no paid odds enrichment)."""
    from src.ingestion.espn import ESPNPublicAdapter

    data = ESPNPublicAdapter(timeout_seconds=10, enrich_with_the_odds_api=False).fetch_games_and_odds(date_str=date_str)
    return list(data.get("games") or [])


def _daily_discovery(
    *,
    host: str | None,
    now: datetime,
    fetch_games: GamesFetcher,
    env: Mapping[str, str],
) -> Response:
    today_et = now.astimezone(SCHEDULE_TZ).date()
    dates = [today_et.isoformat(), (today_et + timedelta(days=1)).isoformat()]
    games: list[dict[str, Any]] = []
    errors: list[str] = []
    for date_str in dates:
        try:
            games.extend(fetch_games(date_str))
        except Exception as exc:  # one unavailable date must not hide the other's windows
            errors.append(f"{date_str}: {exc}")
    if errors and not games:
        return 502, {"status": "DISCOVERY_FAILED", "dates": dates, "errors": errors}

    tasks = plan_game_tasks(games, now_utc=now, shadow_mode=True)
    base_url = env.get("WORKER_BASE_URL") or (f"https://{host}" if host else "")
    settings = {
        "project_id": env.get("GCP_PROJECT_ID", ""),
        "region": env.get("GCP_REGION", ""),
        "queue_name": env.get("CLOUD_TASKS_QUEUE", ""),
        "worker_base_url": base_url,
        "oidc_service_account_email": env.get("TASKS_INVOKER_SERVICE_ACCOUNT", ""),
    }
    dispatch = str(env.get("NBA_TASKS_DISPATCH_ENABLED", "")).strip().lower() == "true" and all(settings.values())
    result = dispatch_cloud_tasks(tasks, dry_run=not dispatch, **settings)
    body = {
        "status": "DISPATCHED" if dispatch else "PLANNED_DRY_RUN",
        "dates": dates,
        "games_found": len(games),
        "planned_count": result["planned_count"],
        "created_count": result["created_count"],
        "deduplicated_count": result["deduplicated_count"],
        "errors": errors,
    }
    logger.info("daily discovery: %s", json.dumps(body, ensure_ascii=False))
    return 200, body


def handle_request(
    method: str,
    path: str,
    raw_body: bytes = b"",
    *,
    host: str | None = None,
    now: datetime | None = None,
    fetch_games: GamesFetcher = fetch_espn_slate,
    env: Mapping[str, str] | None = None,
) -> Response:
    """Routes one request to its handler; returns `(http_status, json_body)`."""
    environ = os.environ if env is None else env
    route = path.split("?", 1)[0].rstrip("/") or "/"
    if method == "GET":
        if route in ("/", "/healthz"):
            return 200, {"status": "ok", "simulation_only": environ.get("SIMULATION_ONLY", "true")}
        return 404, {"error": f"unknown endpoint {route}"}
    if method != "POST":
        return 405, {"error": f"method {method} not allowed"}
    known = route == DISCOVERY_PATH or route in WINDOW_PATHS or route in SHADOW_CYCLE_PATHS
    if not known:
        return 404, {"error": f"unknown endpoint {route}"}
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body.strip() else {}
    except (UnicodeDecodeError, ValueError):
        return 400, {"error": "the body must be a JSON object"}
    if not isinstance(payload, dict):
        return 400, {"error": "the body must be a JSON object"}

    if route == DISCOVERY_PATH:
        return _daily_discovery(
            host=host,
            now=now or datetime.now(timezone.utc),
            fetch_games=fetch_games,
            env=environ,
        )
    if route in WINDOW_PATHS:
        expected = WINDOW_PATHS[route]
        missing = [key for key in ("game_id", "window_name") if not payload.get(key)]
        if missing:
            return 400, {"error": f"missing fields: {', '.join(missing)}"}
        if payload["window_name"] != expected:
            return 400, {"error": f"window {payload['window_name']!r} does not match endpoint {route} ({expected})"}
        body = {
            "status": SHADOW_STATUS,
            "endpoint": route,
            "window_name": expected,
            "game_id": str(payload["game_id"]),
            "game_start_time": payload.get("game_start_time"),
            "detail": "Phase 0 shadow mode: window acknowledged and logged; the decision cycle runs in GitHub Actions.",
        }
        logger.info("game window: %s", json.dumps(body, ensure_ascii=False))
        return 202, body
    body = {
        "status": SHADOW_STATUS,
        "endpoint": route,
        "cycle": SHADOW_CYCLE_PATHS[route],
        "detail": "Phase 0 shadow mode: request acknowledged and logged; the cycle runs in GitHub Actions.",
    }
    logger.info("scheduled cycle: %s", json.dumps(body, ensure_ascii=False))
    return 202, body


class _WorkerHandler(BaseHTTPRequestHandler):
    server_version = "nba-worker/1"

    def _reply(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        self._reply(*handle_request("GET", self.path, host=self.headers.get("Host")))

    def do_POST(self) -> None:  # noqa: N802 (http.server naming)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._reply(413 if length > MAX_BODY_BYTES else 400, {"error": "invalid or too large body"})
            return
        raw = self.rfile.read(length) if length else b""
        self._reply(*handle_request("POST", self.path, raw, host=self.headers.get("Host")))

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 (stdlib signature)
        logger.info("%s %s", self.address_string(), format % args)


def build_server(port: int, bind: str = "0.0.0.0") -> ThreadingHTTPServer:
    """HTTP server on `bind:port` (Cloud Run requires 0.0.0.0 and the `$PORT` it sets)."""
    return ThreadingHTTPServer((bind, port), _WorkerHandler)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    port = int(os.environ.get("PORT", "8080"))
    server = build_server(port)
    logger.info("nba-worker listening on port %d (SIMULATION_ONLY=%s)", port, os.environ.get("SIMULATION_ONLY", "true"))
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
