/**
 * Computes exponential backoff delay with +/-25% jitter to avoid thundering-herd
 * reconnect storms when Redis or the backend restarts.
 */
export function computeBackoffDelay(
  attempt,
  minMs = 1000,
  maxMs = 30000,
  randomFn = Math.random,
) {
  const safeAttempt = Math.max(0, Number(attempt) || 0);
  const base = Math.min(minMs * 2 ** safeAttempt, maxMs);
  const jitterFactor = 0.75 + randomFn() * 0.5;
  return Math.round(Math.min(maxMs, Math.max(minMs * 0.75, base * jitterFactor)));
}

/**
 * Bounded LRU-style deduplicator and monotonic timestamp guard for real-time events.
 * Prevents duplicate `event_id` delivery and out-of-order stale entity updates.
 */
export function createEventDeduplicator(maxIds = 250) {
  const seenIds = new Set();
  const seenOrder = [];
  const entityTimestamps = new Map();

  const getEntityKey = (event) => {
    if (!event || typeof event !== "object") return null;
    if (event.type?.startsWith("message.") && event.message?.id) {
      return `message:${event.message.id}`;
    }
    if (event.type?.startsWith("task.") && event.data?.task_id) {
      return `task:${event.data.task_id}`;
    }
    if (event.type?.startsWith("comment.") && event.data?.comment_id) {
      return `comment:${event.data.comment_id}`;
    }
    if (event.type?.startsWith("project.") && event.data?.project_id) {
      return `project:${event.data.project_id}`;
    }
    return null;
  };

  const shouldProcess = (event) => {
    if (!event || typeof event !== "object") return false;

    if (event.event_id) {
      if (seenIds.has(event.event_id)) {
        return false;
      }
      seenIds.add(event.event_id);
      seenOrder.push(event.event_id);
      if (seenOrder.length > maxIds) {
        const oldest = seenOrder.shift();
        seenIds.delete(oldest);
      }
    }

    const entityKey = getEntityKey(event);
    if (entityKey && event.timestamp) {
      const ts = Date.parse(event.timestamp);
      if (!Number.isNaN(ts)) {
        const prevTs = entityTimestamps.get(entityKey);
        if (prevTs !== undefined && ts < prevTs) {
          return false;
        }
        entityTimestamps.set(entityKey, ts);
      }
    }

    return true;
  };

  const reset = () => {
    seenIds.clear();
    seenOrder.length = 0;
    entityTimestamps.clear();
  };

  return { shouldProcess, reset };
}
