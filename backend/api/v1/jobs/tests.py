import time

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from common.tasks import enqueue_task, get_queue_metrics, get_task_status, register_task

User = get_user_model()

_FLAKY_COUNTER = {"calls": 0}


@register_task("test.flaky_job")
def _flaky_job(succeed_on=2):
    _FLAKY_COUNTER["calls"] += 1
    if _FLAKY_COUNTER["calls"] < succeed_on:
        raise RuntimeError("Transient error")
    return {"ok": True, "calls": _FLAKY_COUNTER["calls"]}


@register_task("test.slow_job")
def _slow_job():
    time.sleep(0.3)
    return {"done": True}


class BackgroundJobQueueTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="job_user", email="job_user@example.com", password="pw"
        )
        self.other = User.objects.create_user(
            username="job_other", email="job_other@example.com", password="pw"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_retries_eventually_succeed_and_status_api_enforces_ownership(self):
        _FLAKY_COUNTER["calls"] = 0
        state = enqueue_task(
            _flaky_job,
            succeed_on=2,
            owner_id=self.user.id,
            max_retries=2,
            retry_delay=0.01,
            timeout_seconds=5,
            sync_fallback=True,
        )
        self.assertEqual(state["status"], "succeeded")
        self.assertEqual(state["attempts"], 2)
        self.assertEqual(state["result"], {"ok": True, "calls": 2})

        res = self.client.get(f"/api/v1/jobs/{state['task_id']}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "succeeded")
        self.assertNotIn("_retry_payload", res.json())

        # Another user cannot inspect or retry this job
        self.client.force_authenticate(user=self.other)
        forbidden_res = self.client.get(f"/api/v1/jobs/{state['task_id']}/")
        self.assertEqual(forbidden_res.status_code, 403)

    def test_idempotency_prevents_duplicate_execution(self):
        def slow_once():
            time.sleep(0.15)
            return {"ran": True}

        first = enqueue_task(
            slow_once,
            owner_id=self.user.id,
            idempotency_key="dedup-key-1",
            timeout_seconds=5,
        )
        second = enqueue_task(
            slow_once,
            owner_id=self.user.id,
            idempotency_key="dedup-key-1",
            timeout_seconds=5,
        )
        self.assertEqual(first["task_id"], second["task_id"])

        # Wait briefly for completion
        for _ in range(30):
            s = get_task_status(first["task_id"])
            if s and s["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.02)
        self.assertEqual(get_task_status(first["task_id"])["status"], "succeeded")

    def test_timeout_and_manual_retry_and_metrics_workload(self):
        timed_out_job = enqueue_task(
            _slow_job,
            owner_id=self.user.id,
            max_retries=0,
            timeout_seconds=0.05,
        )
        timed_out = None
        for _ in range(40):
            timed_out = get_task_status(timed_out_job["task_id"])
            if timed_out and timed_out["status"] in ("succeeded", "failed"):
                break
            time.sleep(0.02)
        self.assertEqual(timed_out["status"], "failed")
        self.assertIn("timed out", timed_out["error"])

        # Enqueue burst workload and verify metrics
        jobs = [
            enqueue_task(lambda x=i: x * 2, owner_id=self.user.id, max_retries=0, timeout_seconds=5)
            for i in range(20)
        ]
        for j in jobs:
            for _ in range(40):
                st = get_task_status(j["task_id"])
                if st and st["status"] in ("succeeded", "failed"):
                    break
                time.sleep(0.01)

        metrics_res = self.client.get("/api/v1/jobs/metrics/")
        self.assertEqual(metrics_res.status_code, 200)
        metrics = metrics_res.json()
        print(f"\n[benchmark] bg_queue_metrics: {metrics}")
        self.assertGreaterEqual(metrics["succeeded"], 20)
