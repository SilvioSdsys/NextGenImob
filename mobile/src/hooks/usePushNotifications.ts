import { useEffect, useRef } from "react";
import { Platform } from "react-native";
import * as Notifications from "expo-notifications";
import Constants from "expo-constants";
import { useRouter } from "expo-router";
import { api } from "../lib/api";
import { useAuthStore } from "../store/auth";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
});

export type AcceptFromNotification = (assignmentId: number) => Promise<{ lead_id: number } | null>;
export type RejectFromNotification = (assignmentId: number) => Promise<void>;

export function usePushNotifications(
  acceptLeadFromNotification: AcceptFromNotification,
  rejectLeadFromNotification: RejectFromNotification
): void {
  const router = useRouter();
  const token = useAuthStore((s) => s.accessToken);
  const user = useAuthStore((s) => s.user);
  const acceptRef = useRef(acceptLeadFromNotification);
  const rejectRef = useRef(rejectLeadFromNotification);
  acceptRef.current = acceptLeadFromNotification;
  rejectRef.current = rejectLeadFromNotification;

  useEffect(() => {
    if (!token || !user) return;

    let mounted = true;

    const setup = async () => {
      const { status } = await Notifications.requestPermissionsAsync();
      if (!mounted) return;
      if (status !== "granted") return;

      // No web, push exige notification.vapidPublicKey no app.json (VAPID). Evita crash pulando registro.
      if (Platform.OS === "web") return;

      const projectId = Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId;
      const tokenData = await Notifications.getExpoPushTokenAsync({
        projectId: projectId ?? undefined,
      });
      if (!mounted) return;
      try {
        await api.patch("/users/me/push-token", {
          push_token: tokenData.data,
          platform: Platform.OS,
        });
      } catch {
        // silencioso
      }

      await Notifications.setNotificationCategoryAsync("LEAD_ASSIGNMENT", [
        {
          identifier: "ACCEPT",
          buttonTitle: "✅ Aceitar",
          options: { opensAppToForeground: true },
        },
        {
          identifier: "REJECT",
          buttonTitle: "❌ Recusar",
          options: { opensAppToForeground: false, isDestructive: true },
        },
      ]);
    };

    setup();

    const sub = Notifications.addNotificationResponseReceivedListener((response) => {
      const { actionIdentifier, notification } = response;
      const data = notification.request.content.data as { type?: string; assignment_id?: number };
      if (data?.type !== "new_lead" || data?.assignment_id == null) return;
      const assignmentId = Number(data.assignment_id);

      if (actionIdentifier === "ACCEPT") {
        acceptRef.current(assignmentId).then((result) => {
          if (result?.lead_id) router.push({ pathname: "/lead/[id]", params: { id: String(result.lead_id) } });
        }).catch(() => {});
      } else if (actionIdentifier === "REJECT") {
        Promise.resolve(rejectRef.current(assignmentId)).catch(() => {});
      } else {
        router.push(`/roulette/${assignmentId}`);
      }
    });

    return () => {
      mounted = false;
      sub.remove();
    };
  }, [token, user?.user_id, router]);
}
