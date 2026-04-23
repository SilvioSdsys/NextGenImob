import { useEffect, useRef, useCallback } from "react";
import { useAuthStore } from "@/store/auth";
import type { WSInventoryEvent } from "@/types/inventory";

const WS_BASE = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000";

/** URL do WS: suporta base só com host ou já com /api/v1 */
function buildInventoryWsUrl(developmentId: number, token: string): string {
  const base = WS_BASE.replace(/\/$/, "");
  const path = base.endsWith("/api/v1")
    ? `${base}/ws/inventory/${developmentId}`
    : `${base}/api/v1/ws/inventory/${developmentId}`;
  return `${path}?token=${encodeURIComponent(token)}`;
}

export function useInventoryWS(
  developmentId: number | null,
  onEvent: (event: WSInventoryEvent) => void
) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const onEventRef = useRef(onEvent);
  const token = useAuthStore((s) => s.accessToken);

  onEventRef.current = onEvent;

  const connect = useCallback(() => {
    if (!developmentId || !token) return;

    const url = buildInventoryWsUrl(developmentId, token);
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      reconnectAttemptsRef.current = 0;
      const pingInterval = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, 30_000);
      const origClose = ws.onclose;
      ws.onclose = (ev) => {
        clearInterval(pingInterval);
        if (origClose) origClose.call(ws, ev);
      };
    };

    ws.onmessage = (event) => {
      try {
        const data: WSInventoryEvent = JSON.parse(event.data);
        if (data.type !== "pong") onEventRef.current(data);
      } catch (e) {
        console.error("WS inventory parse error", e);
      }
    };

    ws.onerror = () => ws.close();

    ws.onclose = () => {
      wsRef.current = null;
      const delay = Math.min(
        1000 * Math.pow(2, reconnectAttemptsRef.current),
        30_000
      );
      reconnectAttemptsRef.current += 1;
      reconnectTimerRef.current = setTimeout(connect, delay);
    };
  }, [developmentId, token]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) {
        wsRef.current.onclose = () => {};
        wsRef.current.close();
      }
    };
  }, [connect]);
}
