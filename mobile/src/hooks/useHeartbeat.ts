import { useEffect, useRef } from "react";
import { AppState } from "react-native";
import { api } from "../lib/api";
import { useAuthStore } from "../store/auth";

const INTERVAL_MS = 30_000;

export function useHeartbeat(): void {
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const isLoggedIn = useAuthStore((s) => !!s.accessToken);

  useEffect(() => {
    if (!isLoggedIn) {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      return;
    }

    const sendHeartbeat = async () => {
      try {
        await api.post("/brokers/heartbeat");
      } catch {
        // silencioso (ex.: 401 após logout)
      }
    };

    const startInterval = () => {
      sendHeartbeat();
      if (intervalRef.current) clearInterval(intervalRef.current);
      intervalRef.current = setInterval(sendHeartbeat, INTERVAL_MS);
    };

    const stopInterval = () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };

    const subscription = AppState.addEventListener("change", (nextState) => {
      if (nextState === "active") {
        startInterval();
      } else {
        stopInterval();
      }
    });

    if (AppState.currentState === "active") {
      startInterval();
    }

    return () => {
      stopInterval();
      subscription.remove();
    };
  }, [isLoggedIn]);
}
