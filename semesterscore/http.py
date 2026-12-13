"""One shared HTTP layer: 6 h cache, 8 s timeout, 2 retries, health log, and fixtures.

Modes:
  live    - normal; if a call fails and a recorded fixture exists, use it instead
  record  - live, and save every response under fixtures/ (scripts/record_fixtures.py)
  offline - never touch the network; answer only from fixtures
"""
import hashlib
import json
import threading
import time
from datetime import date, datetime
from typing import Any

import requests
import requests_cache
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from semesterscore import config


class ApiError(Exception):
    """Any failed API call; the message is safe to show on screen."""


_session = requests_cache.CachedSession(
    str(config.CACHE_PATH), backend="sqlite", expire_after=config.CACHE_TTL_S,
    allowable_codes=(200,), allowable_methods=("GET", "POST"),
)
_session.headers["User-Agent"] = config.USER_AGENT
_retry = Retry(total=config.RETRIES, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504),
               allowed_methods=("GET", "POST"), respect_retry_after_header=False)  # never stall the demo
_session.mount("https://", HTTPAdapter(max_retries=_retry, pool_maxsize=16))

HEALTH: dict[str, dict] = {}
_lock = threading.Lock()
_state = {"mode": "live"}
_META = config.FIXTURE_DIR / "meta.json"


def set_mode(mode: str) -> None:
    assert mode in ("live", "record", "offline"), mode
    _state["mode"] = mode
    if mode == "record":
        config.FIXTURE_DIR.mkdir(exist_ok=True)
        _META.write_text(json.dumps({"recorded_on": date.today().isoformat()}))
        # recording is prep, not the demo: retry harder (2, 4, 8, 16 s) instead of degrading straight away.
        # Retry-After is ignored on purpose: a spent daily budget answers with a ~10-hour wait.
        patient = Retry(total=5, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                        allowed_methods=("GET", "POST"), respect_retry_after_header=False)
        _session.mount("https://", HTTPAdapter(max_retries=patient, pool_maxsize=16))


def mode() -> str:
    return _state["mode"]


def today() -> date:
    """'Now' for every date window. Offline uses the recording date so fixture keys still match."""
    if _state["mode"] == "offline" and _META.exists():
        return date.fromisoformat(json.loads(_META.read_text())["recorded_on"])
    return date.today()


def _record(api: str, status: Any, ms: float, note: str = "") -> None:
    with _lock:
        HEALTH[api] = {"status": status, "latency_ms": round(ms), "note": note,
                       "last_called": datetime.now().strftime("%H:%M:%S")}


def _fixture_path(api: str, url: str, params: dict | None, body: Any):
    key = json.dumps([url, sorted((params or {}).items()), body], sort_keys=True, default=str)
    slug = "".join(c if c.isalnum() else "_" for c in api.lower())
    return config.FIXTURE_DIR / slug / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")


def request_json(api: str, url: str, params: dict | None = None, method: str = "GET",
                 json_body: Any = None, empty_ok: bool = False) -> Any:
    """Call an API and return parsed JSON. Raises ApiError (after trying a fixture fallback)."""
    fixture = _fixture_path(api, url, params, json_body)
    if _state["mode"] == "offline":
        if fixture.exists():
            _record(api, "fixture", 0, "offline")
            return json.loads(fixture.read_text())
        _record(api, "missing", 0, "no fixture")
        raise ApiError(f"{api}: no offline fixture")

    t0 = time.perf_counter()
    try:
        r = _session.request(method, url, params=params, json=json_body, timeout=config.TIMEOUT_S)
        ms = (time.perf_counter() - t0) * 1000
        if r.status_code == 204 and empty_ok:
            data = None
        elif not r.ok:
            raise ApiError(f"{api}: HTTP {r.status_code}")
        else:
            data = r.json()
        _record(api, r.status_code, ms, "cached" if getattr(r, "from_cache", False) else "")
    except (requests.RequestException, ValueError, ApiError) as e:
        ms = (time.perf_counter() - t0) * 1000
        if fixture.exists():  # live failed: fall back to the last recorded answer
            _record(api, "fixture", ms, f"live failed ({type(e).__name__}), used fixture")
            return json.loads(fixture.read_text())
        _record(api, "ERR", ms, str(e)[:60])
        raise e if isinstance(e, ApiError) else ApiError(f"{api}: {type(e).__name__}") from e

    if _state["mode"] == "record":
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(json.dumps(data))
    return data
