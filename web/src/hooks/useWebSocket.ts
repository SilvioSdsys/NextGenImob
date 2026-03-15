import { useEffect, useRef, useState } from "react";
import { io, type Socket } from "socket.io-client";
import { useAuthStore } from "../store/auth";
import type { Lead } from "../types/leads";

const WS_BASE = "http://localhost:8000";

export interface NotificationMsg {
  type: string;
  title?: string;
  body?: string;
  data?: Record<string, unknown>;
}

export interface WebSocketCallbacks {
  onNewLead?: (lead: Lead) => void;
  onLeadUpdated?: (lead: Lead) => void;
  onNotification?: (msg: NotificationMsg) => void;
}

export interface WebSocketState {
  isConnected: boolean;
  lastEvent: string | null;
}

const WS_ENABLED = false; // Fase 2: ativar quando backend tiver Socket.IO (pip install python-socketio)

export function useWebSocket(
  userId: number,
  callbacks: WebSocketCallbacks
): WebSocketState {
  const [isConnected, setIsConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<string | null>(null);
  const socketRef = useRef<Socket | null>(null);
  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;
  const token = useAuthStore((s) => s.accessToken);

  useEffect(() => {
    if (!WS_ENABLED || !token || userId <= 0) return;

    const socket = io(WS_BASE, {
      path: "/ws",
      auth: { token },
      transports: ["websocket", "polling"],
    });
    socketRef.current = socket;

    socket.on("connect", () => setIsConnected(true));
    socket.on("disconnect", () => setIsConnected(false));
    socket.on("connect_error", () => setIsConnected(false));

    socket.on("new_lead", (lead: Lead) => {
      setLastEvent("new_lead");
      callbacksRef.current.onNewLead?.(lead);
    });
    socket.on("lead_updated", (lead: Lead) => {
      setLastEvent("lead_updated");
      callbacksRef.current.onLeadUpdated?.(lead);
    });
    socket.on("notification", (msg: NotificationMsg) => {
      setLastEvent("notification");
      callbacksRef.current.onNotification?.(msg);
    });

    return () => {
      socket.disconnect();
      socketRef.current = null;
      setIsConnected(false);
    };
  }, [userId, token]);

  return { isConnected, lastEvent };
}
