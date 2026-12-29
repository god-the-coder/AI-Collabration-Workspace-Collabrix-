import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone

from django.conf import settings
from django.core.cache import cache
from django.db import connections

logger = logging.getLogger(__name__)

TASK_PREFIX = "collabrix:bg_task:"
LOCK_PREFIX = "collabrix:bg_lock:"
DEFAULT_TASK_TTL = 3600  # 1 hour

_executor_lock = threading.Lock()
_executor = None
_metrics_lock = threading.Lock()
_metrics = {
    "enqueued": 0,
    "deduplicated": 0,
    "succeeded": 0,
    "failed": 0,
    "retried": 0,
    "timed_out": 0,
    "total_duration_ms": 0.0,
    "active_workers": 0,
}
_task_registry = {}


def _get_executor():
    global _executor
    with _executor_lock:
        if _executor is None:
            max_workers = getattr(settings, "BG_TASK_MAX_WORKERS", 4)
            _executor = ThreadPoolExecutor(
                max_workers=max_workers,
                thread_name_prefix="collabrix-bg",
            )
        return _executor


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _save_task_state(state, ttl=DEFAULT_TASK_TTL):
    cache.set(f"{TASK_PREFIX}{state['task_id']}", state, timeout=ttl)


def get_task_status(task_id):
    return cache.get(f"{TASK_PREFIX}{task_id}")


def get_queue_metrics():
    with _metrics_lock:
        completed = _metrics["succeeded"] + _metrics["failed"]
        avg_ms = round(_metrics["total_duration_ms"] / completed, 2) if completed else 0.0
        return {
            **_metrics,
            "avg_duration_ms": avg_ms,
        }


def register_task(name):
    """Decorator to register a named background task function for safe retries."""
    def decorator(fn):
        _task_registry[name] = fn
        fn.task_name = name
        return fn
    return decorator


def _run_with_timeout(fn, args, kwargs, timeout_seconds):
    if not timeout_seconds or timeout_seconds <= 0:
        return fn(*args, **kwargs)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="collabrix-timeout") as runner:
        future = runner.submit(fn, *args, **kwargs)
        return future.result(timeout=timeout_seconds)


def _execute_task(
    task_id,
    task_name,
    fn,
    args,
    kwargs,
    max_retries,
    retry_delay,
    timeout_seconds,
    idempotency_key,
    close_connections=True,
):
    with _metrics_lock:
        _metrics["active_workers"] += 1

    start = time.perf_counter()
    state = get_task_status(task_id) or {
        "task_id": task_id,
        "name": task_name,
        "created_at": _now_iso(),
    }
    state["status"] = "running"
    state["started_at"] = _now_iso()
    _save_task_state(state)

    last_error = None
    try:
        for attempt in range(1, max_retries + 2):
            state["attempts"] = attempt
            try:
                result = _run_with_timeout(fn, args, kwargs, timeout_seconds)
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                state["status"] = "succeeded"
                state["finished_at"] = _now_iso()
                state["duration_ms"] = elapsed_ms
                state["result"] = result
                state["error"] = None
                _save_task_state(state)
                with _metrics_lock:
                    _metrics["succeeded"] += 1
                    _metrics["total_duration_ms"] += elapsed_ms
                return state
            except FuturesTimeoutError:
                last_error = f"Task timed out after {timeout_seconds}s"
                with _metrics_lock:
                    _metrics["timed_out"] += 1
                logger.warning("Background task %s (%s) timed out on attempt %s", task_name, task_id, attempt)
            except Exception as exc:
                last_error = str(exc) or exc.__class__.__name__
                logger.warning(
                    "Background task %s (%s) failed on attempt %s: %s",
                    task_name,
                    task_id,
                    attempt,
                    last_error,
                )

            if attempt <= max_retries:
                state["status"] = "retrying"
                state["error"] = last_error
                _save_task_state(state)
                with _metrics_lock:
                    _metrics["retried"] += 1
                backoff = retry_delay * (2 ** (attempt - 1))
                if backoff > 0:
                    time.sleep(backoff)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        state["status"] = "failed"
        state["finished_at"] = _now_iso()
        state["duration_ms"] = elapsed_ms
        state["error"] = last_error
        _save_task_state(state)
        with _metrics_lock:
            _metrics["failed"] += 1
            _metrics["total_duration_ms"] += elapsed_ms
        return state
    finally:
        if idempotency_key:
            cache.delete(f"{LOCK_PREFIX}{idempotency_key}")
        if close_connections:
            connections.close_all()
        with _metrics_lock:
            _metrics["active_workers"] = max(0, _metrics["active_workers"] - 1)


def enqueue_task(
    fn,
    *args,
    owner_id=None,
    task_name=None,
    max_retries=2,
    retry_delay=0.25,
    timeout_seconds=30,
    idempotency_key=None,
    sync_fallback=False,
    **kwargs,
):
    """
    Enqueue a callable for background execution with Redis/cache status tracking,
    idempotency deduplication, exponential retries, and timeout enforcement.
    """
    name = task_name or getattr(fn, "task_name", None) or getattr(fn, "__name__", "task")

    if idempotency_key:
        lock_key = f"{LOCK_PREFIX}{idempotency_key}"
        new_id = str(uuid.uuid4())
        acquired = cache.add(lock_key, new_id, timeout=max(60, int(timeout_seconds) * 2))
        if not acquired:
            existing_id = cache.get(lock_key)
            if existing_id:
                existing_state = get_task_status(existing_id)
                if existing_state:
                    with _metrics_lock:
                        _metrics["deduplicated"] += 1
                    return existing_state
        task_id = new_id
    else:
        task_id = str(uuid.uuid4())

    state = {
        "task_id": task_id,
        "name": name,
        "owner_id": str(owner_id) if owner_id else None,
        "status": "queued",
        "attempts": 0,
        "max_retries": max_retries,
        "timeout_seconds": timeout_seconds,
        "idempotency_key": idempotency_key,
        "created_at": _now_iso(),
        "started_at": None,
        "finished_at": None,
        "duration_ms": None,
        "result": None,
        "error": None,
        "_retry_payload": {
            "args": args,
            "kwargs": kwargs,
            "max_retries": max_retries,
            "retry_delay": retry_delay,
            "timeout_seconds": timeout_seconds,
        }
        if name in _task_registry
        else None,
    }
    _save_task_state(state)

    with _metrics_lock:
        _metrics["enqueued"] += 1

    if sync_fallback:
        return _execute_task(
            task_id,
            name,
            fn,
            args,
            kwargs,
            max_retries,
            retry_delay,
            None,
            idempotency_key,
            close_connections=False,
        )

    _get_executor().submit(
        _execute_task,
        task_id,
        name,
        fn,
        args,
        kwargs,
        max_retries,
        retry_delay,
        timeout_seconds,
        idempotency_key,
        True,
    )
    return state


def retry_task(task_id, owner_id=None):
    state = get_task_status(task_id)
    if not state:
        return None
    if owner_id is not None and state.get("owner_id") != str(owner_id):
        return "forbidden"
    fn = _task_registry.get(state.get("name"))
    retry_payload = state.get("_retry_payload")
    if not fn or not retry_payload:
        return "unretryable"

    return enqueue_task(
        fn,
        *retry_payload.get("args", ()),
        owner_id=state.get("owner_id"),
        task_name=state.get("name"),
        max_retries=retry_payload.get("max_retries", 2),
        retry_delay=retry_payload.get("retry_delay", 0.25),
        timeout_seconds=retry_payload.get("timeout_seconds", 30),
        **retry_payload.get("kwargs", {}),
    )
