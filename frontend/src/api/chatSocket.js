import { env } from "../config";
import { computeBackoffDelay, createEventDeduplicator } from "../lib/realtimeDedup";

const MIN_RECONNECT_MS = 1000;
const MAX_RECONNECT_MS = 30000;
const HEARTBEAT_INTERVAL_MS = 30000;

export function buildChatSocketUrl() {
  const apiUrl = env.API_URL || window.location.origin;
  const parsed = new URL(apiUrl, window.location.origin);
  const wsProtocol = parsed.protocol === "https:" ? "wss:" : "ws:";
  const basePath = parsed.pathname.replace(/\/api\/?$/, "");
  return `${wsProtocol}//${parsed.host}${basePath}/ws/communications/`;
}

/**
 * Creates a reconnecting WebSocket client for `/ws/communications/`
 * with jittered exponential backoff, online fast-reconnect, and event deduplication.
 */
export function createChatSocket({
  onStatusChange,
  onEvent,
  onReconnect,
} = {}) {
  let socket = null;
  let reconnectTimer = null;
  let heartbeatTimer = null;
  let attempt = 0;
  let manuallyClosed = false;
  let hasOpenedBefore = false;
  const deduplicator = createEventDeduplicator();

  const clearTimers = () => {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (heartbeatTimer) {
      clearInterval(heartbeatTimer);
      heartbeatTimer = null;
    }
  };

  const startHeartbeat = () => {
    if (heartbeatTimer) clearInterval(heartbeatTimer);
    heartbeatTimer = setInterval(() => {
      if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "ping" }));
      }
    }, HEARTBEAT_INTERVAL_MS);
  };

  const scheduleReconnect = () => {
    if (manuallyClosed) return;
    onStatusChange?.("reconnecting");
    const delay = computeBackoffDelay(attempt, MIN_RECONNECT_MS, MAX_RECONNECT_MS);
    attempt += 1;

    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, delay);
  };

  const handleOnline = () => {
    if (manuallyClosed) return;
    if (!socket || socket.readyState === WebSocket.CLOSED) {
      if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      attempt = 0;
      connect();
    }
  };

  const connect = () => {
    if (manuallyClosed) return;
    if (
      socket &&
      (socket.readyState === WebSocket.OPEN ||
        socket.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    window.addEventListener("online", handleOnline);
    onStatusChange?.(hasOpenedBefore ? "reconnecting" : "connecting");

    try {
      socket = new WebSocket(buildChatSocketUrl());
    } catch {
      scheduleReconnect();
      return;
    }

    socket.onopen = () => {
      const isReconnect = hasOpenedBefore;
      hasOpenedBefore = true;
      attempt = 0;
      onStatusChange?.("connected");
      startHeartbeat();
      if (isReconnect) {
        onReconnect?.();
      }
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data?.type === "pong") return;
        if (!deduplicator.shouldProcess(data)) return;
        onEvent?.(data);
      } catch {
        // Ignore malformed frames so a bad packet cannot crash the client.
      }
    };

    socket.onerror = () => {
      // onclose handles cleanup and reconnect scheduling.
    };

    socket.onclose = (event) => {
      if (heartbeatTimer) {
        clearInterval(heartbeatTimer);
        heartbeatTimer = null;
      }
      socket = null;

      // 4401 = unauthenticated/revoked session; don't spin-reconnect.
      if (manuallyClosed || event.code === 4401) {
        onStatusChange?.("disconnected");
        return;
      }

      scheduleReconnect();
    };
  };

  const disconnect = () => {
    manuallyClosed = true;
    window.removeEventListener("online", handleOnline);
    clearTimers();
    deduplicator.reset();
    if (socket) {
      socket.close(1000, "Client closed");
      socket = null;
    }
    onStatusChange?.("disconnected");
  };

  const send = (payload) => {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(payload));
    return true;
  };

  return { connect, disconnect, send };
}

let sharedClient = null;
let refCount = 0;
let currentStatus = "idle";
const eventListeners = new Set();
const statusListeners = new Set();
const reconnectListeners = new Set();

function ensureSharedClient() {
  if (sharedClient) return sharedClient;
  sharedClient = createChatSocket({
    onStatusChange: (status) => {
      currentStatus = status;
      statusListeners.forEach((cb) => cb(status));
    },
    onEvent: (event) => {
      eventListeners.forEach((cb) => cb(event));
    },
    onReconnect: () => {
      reconnectListeners.forEach((cb) => cb());
    },
  });
  return sharedClient;
}

/**
 * Shared ref-counted WebSocket manager so DashboardLayout, Chats, and
 * background query sync share one WebSocket per browser tab.
 */
export function getSharedRealtimeClient() {
  return {
    acquire() {
      refCount += 1;
      const client = ensureSharedClient();
      if (refCount === 1) {
        client.connect();
      }
      return () => {
        refCount = Math.max(0, refCount - 1);
        if (refCount === 0 && sharedClient) {
          sharedClient.disconnect();
          sharedClient = null;
          currentStatus = "idle";
        }
      };
    },
    subscribe({ onEvent, onStatusChange, onReconnect } = {}) {
      if (onEvent) eventListeners.add(onEvent);
      if (onStatusChange) {
        statusListeners.add(onStatusChange);
        onStatusChange(currentStatus);
      }
      if (onReconnect) reconnectListeners.add(onReconnect);

      return () => {
        if (onEvent) eventListeners.delete(onEvent);
        if (onStatusChange) statusListeners.delete(onStatusChange);
        if (onReconnect) reconnectListeners.delete(onReconnect);
      };
    },
    send(payload) {
      return sharedClient ? sharedClient.send(payload) : false;
    },
  };
}
