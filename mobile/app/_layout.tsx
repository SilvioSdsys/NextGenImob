import { useEffect, useState, useMemo } from "react";
import { Stack, useRouter } from "expo-router";
import axios from "axios";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuthStore } from "../src/store/auth";
import { getRefreshToken } from "../src/lib/secureStorage";

const REFRESH_URL = `${(process.env.EXPO_PUBLIC_GAMCONVERSAO_URL ?? "http://localhost:8001/api/v1").replace(/\/$/, "")}/auth/refresh`;

export default function RootLayout() {
  const [ready, setReady] = useState(false);
  const router = useRouter();
  const setTokens = useAuthStore((s) => s.setTokens);
  const queryClient = useMemo(() => new QueryClient(), []);

  useEffect(() => {
    let cancelled = false;

    async function tryRefresh() {
      const refreshToken = await getRefreshToken();
      if (!refreshToken) {
        if (!cancelled) setReady(true);
        return;
      }
      try {
        const { data } = await axios.post<{
          access_token: string;
          user?: { email?: string; user_id?: number; tenant_id?: number; permissions?: string[] };
        }>(REFRESH_URL, { refresh_token: refreshToken }, { timeout: 10_000 });
        if (cancelled) return;
        setTokens(data.access_token, {
          email: data.user?.email ?? "",
          user_id: data.user?.user_id ?? 0,
          tenant_id: data.user?.tenant_id ?? 0,
          permissions: data.user?.permissions ?? [],
        });
      } catch {
        // Refresh falhou; usuário vai para login via index ou (app)/_layout
      }
      if (!cancelled) setReady(true);
    }

    tryRefresh();
    return () => {
      cancelled = true;
    };
  }, [setTokens]);

  useEffect(() => {
    if (!ready) return;
    const accessToken = useAuthStore.getState().accessToken;
    if (accessToken === null) {
      router.replace("/(auth)/login");
    }
  }, [ready, router]);

  if (!ready) {
    return null;
  }

  return (
    <QueryClientProvider client={queryClient}>
      <GestureHandlerRootView style={{ flex: 1 }}>
        <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="(auth)" />
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="(app)" />
      <Stack.Screen name="roulette/[assignmentId]" options={{ headerShown: false }} />
      <Stack.Screen name="lead/[id]" options={{ headerShown: false }} />
        </Stack>
      </GestureHandlerRootView>
    </QueryClientProvider>
  );
}
