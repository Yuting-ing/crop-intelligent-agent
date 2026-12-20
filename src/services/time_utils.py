"""Time and ID helpers for M3 tasks and API requests."""

import secrets
from datetime import datetime, timedelta, timezone

ASIA_SHANGHAI = timezone(timedelta(hours=8))


def utc_now_z() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def local_now() -> datetime:
    return datetime.now(ASIA_SHANGHAI)


def make_task_id() -> str:
    return "task_%s_%s" % (local_now().strftime("%Y%m%d_%H%M%S"), secrets.token_hex(2))


def make_request_id() -> str:
    return "req_%s_%s" % (local_now().strftime("%Y%m%d"), secrets.token_hex(2))