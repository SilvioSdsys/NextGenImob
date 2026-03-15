import { useCallback } from "react";
import { Tabs } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { useHeartbeat } from "../../src/hooks/useHeartbeat";
import {
  usePushNotifications,
  type AcceptFromNotification,
  type RejectFromNotification,
} from "../../src/hooks/usePushNotifications";
import { api } from "../../src/lib/api";
import type { AcceptResponse } from "../../src/types/leads";

export default function TabsLayout() {
  useHeartbeat();

  const acceptFromNotification: AcceptFromNotification = useCallback(async (assignmentId) => {
    try {
      const { data } = await api.post<AcceptResponse>(`/roulette/accept/${assignmentId}`);
      return { lead_id: data.lead_id };
    } catch {
      return null;
    }
  }, []);

  const rejectFromNotification: RejectFromNotification = useCallback(async (assignmentId) => {
    try {
      await api.post(`/roulette/reject/${assignmentId}`);
    } catch {
      // silencioso
    }
  }, []);

  usePushNotifications(acceptFromNotification, rejectFromNotification);

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: "#2563eb",
        tabBarInactiveTintColor: "#64748b",
        headerShown: true,
      }}
    >
      <Tabs.Screen name="index" options={{ href: null }} />
      <Tabs.Screen
        name="leads"
        options={{
          title: "Leads",
          tabBarIcon: ({ color, size }) => <Ionicons name="people" size={size} color={color} />,
        }}
      />
      <Tabs.Screen
        name="inbox"
        options={{
          title: "Inbox",
          tabBarIcon: ({ color, size }) => <Ionicons name="chatbubbles" size={size} color={color} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: "Perfil",
          tabBarIcon: ({ color, size }) => <Ionicons name="person" size={size} color={color} />,
        }}
      />
    </Tabs>
  );
}
