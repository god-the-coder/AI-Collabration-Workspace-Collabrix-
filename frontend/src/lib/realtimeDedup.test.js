import assert from "node:assert/strict";
import test from "node:test";
import { computeBackoffDelay, createEventDeduplicator } from "./realtimeDedup.js";

test("computeBackoffDelay applies bounded exponential backoff with jitter", () => {
  const low = computeBackoffDelay(0, 1000, 30000, () => 0);
  const high = computeBackoffDelay(0, 1000, 30000, () => 1);
  assert.equal(low, 750);
  assert.equal(high, 1250);

  const capped = computeBackoffDelay(10, 1000, 30000, () => 1);
  assert.equal(capped, 30000);
});

test("createEventDeduplicator drops duplicate event_id and stale out-of-order updates", () => {
  const dedup = createEventDeduplicator(3);

  const ev1 = {
    type: "task.updated",
    event_id: "e1",
    timestamp: "2026-12-29T10:00:05Z",
    data: { task_id: "t1" },
  };
  assert.equal(dedup.shouldProcess(ev1), true);
  // Duplicate event_id
  assert.equal(dedup.shouldProcess({ ...ev1 }), false);

  // Older timestamp for same task is stale -> dropped
  const stale = {
    type: "task.updated",
    event_id: "e2",
    timestamp: "2026-12-29T10:00:01Z",
    data: { task_id: "t1" },
  };
  assert.equal(dedup.shouldProcess(stale), false);

  // Newer timestamp -> accepted
  const newer = {
    type: "task.updated",
    event_id: "e3",
    timestamp: "2026-12-29T10:00:10Z",
    data: { task_id: "t1" },
  };
  assert.equal(dedup.shouldProcess(newer), true);
});
