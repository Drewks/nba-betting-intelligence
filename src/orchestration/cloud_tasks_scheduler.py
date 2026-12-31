"""
Deterministic per-game NBA Cloud Tasks window planner and OIDC HTTP dispatcher.

Replaces GitHub Actions cron schedules (1h-4h16m delay) and 5.4h closing_capture.yml polling
loops with exact per-game Cloud Tasks scheduled against each game's real UTC `game_start_time`:

  - T_MINUS_24H  (-1440m): Opening odds capture + initial fundamental forecast
  - T_MINUS_6H   (-360m):  Post-1:30 PM ET injury report + 9:00 AM ET official referee crew
  - T_MINUS_90M  (-90m):   Post-5:30 PM ET injury report + sharp steam check
  - T_MINUS_25M  (-25m):   Confirmed starting lineups + final pre-tipoff edge evaluation
  - T_MINUS_2M   (-2m):    Sharp closing line capture (Pinnacle eu CLV benchmark)
  - T_PLUS_165M  (+165m):  Final boxscore ingestion + settlement verification

Task IDs are deterministic (`{game_id}__{window}__{matchday_date}`) so repeated daily discovery
runs are strictly idempotent (Cloud Tasks returns HTTP 409 ALREADY_EXISTS on duplicates).
"""

from __future__ import annotations

import importlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from src.validation.validator import parse_iso_utc

_TASK_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")


@dataclass(frozen=True)
class GameWindowSpec:
    """Declarative scheduling window relative to a game's tip-off timestamp."""

    name: str
    offset_minutes: int
    endpoint_path: str
    description: str
    grace_minutes: int = 5


NBA_GAME_WINDOWS: tuple[GameWindowSpec, ...] = (
    GameWindowSpec(
        name="T_MINUS_24H",
        offset_minutes=-1440,
        endpoint_path="/tasks/window/opening",
        description="Opening odds capture and early fundamental projection",
        grace_minutes=60,
    ),
    GameWindowSpec(
        name="T_MINUS_6H",
        offset_minutes=-360,
        endpoint_path="/tasks/window/injury-130pm",
        description="Post-1:30 PM ET official NBA injury PDF and 9:00 AM ET referee crew",
        grace_minutes=30,
    ),
    GameWindowSpec(
        name="T_MINUS_90M",
        offset_minutes=-90,
        endpoint_path="/tasks/window/injury-530pm",
        description="Post-5:30 PM ET official NBA injury PDF and sharp line movement audit",
        grace_minutes=15,
    ),
    GameWindowSpec(
        name="T_MINUS_25M",
        offset_minutes=-25,
        endpoint_path="/tasks/window/lineups-t25m",
        description="Confirmed starting lineups and final pre-tipoff prediction & edge check",
        grace_minutes=10,
    ),
    GameWindowSpec(
        name="T_MINUS_2M",
        offset_minutes=-2,
        endpoint_path="/tasks/window/closing-clv",
        description="Exact pre-tipoff sharp closing line capture (Pinnacle eu CLV benchmark)",
        grace_minutes=2,
    ),
    GameWindowSpec(
        name="T_PLUS_165M",
        offset_minutes=165,
        endpoint_path="/tasks/window/settlement",
        description="Post-game boxscore ingestion, settlement, and CLV shock check",
        grace_minutes=60,
    ),
)


@dataclass(frozen=True)
class PlannedGameTask:
    """A concrete, idempotent Cloud Tasks payload for a single NBA game window."""

    task_id: str
    game_id: str
    matchday_date: str
    window_name: str
    endpoint_path: str
    schedule_time_utc: datetime
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "game_id": self.game_id,
            "matchday_date": self.matchday_date,
            "window_name": self.window_name,
            "endpoint_path": self.endpoint_path,
            "schedule_time_utc": self.schedule_time_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "payload": self.payload,
        }


def build_idempotent_task_id(game_id: str, window_name: str, matchday_date: str) -> str:
    """Builds a Cloud Tasks-safe deterministic task ID (max 500 chars, `[A-Za-z0-9_-]+`)."""
    raw = f"{game_id}__{window_name}__{matchday_date}"
    sanitized = _TASK_ID_RE.sub("_", raw).strip("_")
    return sanitized[:200]


def plan_game_tasks(
    games: list[dict[str, Any]],
    *,
    now_utc: datetime | None = None,
    windows: tuple[GameWindowSpec, ...] = NBA_GAME_WINDOWS,
    shadow_mode: bool = True,
) -> list[PlannedGameTask]:
    """
    Plans exact per-game Cloud Tasks for all SCHEDULED games whose windows have not expired.

    - Ignores games with status != 'SCHEDULED'.
    - Skips windows strictly older than `now_utc - grace_minutes`.
    - Clamps windows that fall within the grace window (`now_utc - grace <= target < now_utc`)
      to `now_utc + 15s` so late discovery runs still catch near-term windows cleanly.
    - Returns tasks sorted chronologically by `(schedule_time_utc, game_id, window_name)`.
    """
    ref_now = now_utc or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)
    else:
        ref_now = ref_now.astimezone(timezone.utc)

    planned: list[PlannedGameTask] = []
    for g in games:
        status = str(g.get("status") or "SCHEDULED").upper()
        if status != "SCHEDULED":
            continue
        game_id = str(g["game_id"])
        matchday_date = str(g.get("matchday_date") or "")[:10]
        tipoff = parse_iso_utc(str(g["game_start_time"])).astimezone(timezone.utc)

        for spec in windows:
            target_time = tipoff + timedelta(minutes=spec.offset_minutes)
            grace_floor = ref_now - timedelta(minutes=spec.grace_minutes)
            if target_time < grace_floor:
                continue
            scheduled_time = target_time if target_time >= ref_now else (ref_now + timedelta(seconds=15))
            resolved_matchday = matchday_date or tipoff.strftime("%Y-%m-%d")
            task_id = build_idempotent_task_id(game_id, spec.name, resolved_matchday)
            payload: dict[str, Any] = {
                "game_id": game_id,
                "matchday_date": resolved_matchday,
                "game_start_time": tipoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "window_name": spec.name,
                "offset_minutes": spec.offset_minutes,
                "shadow_mode": shadow_mode,
            }
            planned.append(
                PlannedGameTask(
                    task_id=task_id,
                    game_id=game_id,
                    matchday_date=resolved_matchday,
                    window_name=spec.name,
                    endpoint_path=spec.endpoint_path,
                    schedule_time_utc=scheduled_time,
                    payload=payload,
                )
            )

    planned.sort(key=lambda t: (t.schedule_time_utc, t.game_id, t.window_name))
    return planned


def dispatch_cloud_tasks(
    tasks: list[PlannedGameTask],
    *,
    project_id: str,
    region: str,
    queue_name: str,
    worker_base_url: str,
    oidc_service_account_email: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Dispatches planned tasks to Google Cloud Tasks with OIDC auth (or returns dry-run plan).
    Treats Cloud Tasks ALREADY_EXISTS (HTTP 409) as idempotent deduplication rather than error.
    """
    base = worker_base_url.rstrip("/")
    if dry_run:
        return {
            "dry_run": True,
            "planned_count": len(tasks),
            "created_count": 0,
            "deduplicated_count": 0,
            "tasks": [
                {
                    **t.to_dict(),
                    "target_url": f"{base}{t.endpoint_path}",
                }
                for t in tasks
            ],
        }

    tasks_v2 = importlib.import_module("google.cloud.tasks_v2")
    exceptions_mod = importlib.import_module("google.api_core.exceptions")
    timestamp_pb2 = importlib.import_module("google.protobuf.timestamp_pb2")

    client = tasks_v2.CloudTasksClient()
    parent = client.queue_path(project_id, region, queue_name)

    created = 0
    deduplicated = 0
    for item in tasks:
        ts = timestamp_pb2.Timestamp()
        ts.FromDatetime(item.schedule_time_utc)
        task_name = client.task_path(project_id, region, queue_name, item.task_id)
        task_body: dict[str, Any] = {
            "name": task_name,
            "schedule_time": ts,
            "http_request": {
                "http_method": tasks_v2.HttpMethod.POST,
                "url": f"{base}{item.endpoint_path}",
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps(item.payload, ensure_ascii=False, sort_keys=True).encode("utf-8"),
                "oidc_token": {
                    "service_account_email": oidc_service_account_email,
                    "audience": base,
                },
            },
        }
        try:
            client.create_task(parent=parent, task=task_body)
            created += 1
        except exceptions_mod.AlreadyExists:
            deduplicated += 1

    return {
        "dry_run": False,
        "planned_count": len(tasks),
        "created_count": created,
        "deduplicated_count": deduplicated,
    }
