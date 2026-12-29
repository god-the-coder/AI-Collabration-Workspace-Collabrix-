import { env } from "../config";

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
 * Creates a reconnecting WebSocket client for `/ws/communications/`.
 * Authentication relies on the existing `access_token` cookie sent
 * automatically by the browser on same-origin / credentialed WS upgrades.
 */
export function createChatSocket({
  onStatusChange,
  onEvent,
  onReconnect,
} = {}) {
  let socket = null;
  let reconnectTimer = null;
  let heartbeatTimer = null;
  let reconnectDelay = MIN_RECONNECT_MS;
  let manuallyClosed = false;
  let hasOpenedBefore = false;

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
    const delay = reconnectDelay;
    reconnectDelay = Math.min(reconnectDelay * 2, MAX_RECONNECT_MS);

    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, delay);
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
      reconnectDelay = MIN_RECONNECT_MS;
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
    clearTimers();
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
