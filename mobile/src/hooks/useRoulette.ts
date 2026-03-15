import { useState, useCallback } from "react";
import { useRouter } from "expo-router";
import * as Haptics from "expo-haptics";
import { Linking } from "react-native";
import { api } from "../lib/api";
import { useRouletteStore } from "../store/roulette";
import type { AcceptResponse } from "../types/leads";

export function useRoulette(assignmentId: number) {
  const router = useRouter();
  const setWhatsAppLink = useRouletteStore((s) => s.setWhatsAppLink);
  const [isAccepting, setIsAccepting] = useState(false);
  const [isRejecting, setIsRejecting] = useState(false);

  const acceptLead = useCallback(async (): Promise<{ lead_id: number; whatsapp_link: string } | null> => {
    setIsAccepting(true);
    try {
      const { data } = await api.post<AcceptResponse>(`/roulette/accept/${assignmentId}`);
      setWhatsAppLink(data.whatsapp_link);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      const result = { lead_id: data.lead_id, whatsapp_link: data.whatsapp_link };
      router.replace({ pathname: "/lead/[id]", params: { id: String(data.lead_id) } });
      setTimeout(() => {
        if (data.whatsapp_link) Linking.openURL(data.whatsapp_link);
      }, 500);
      return result;
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } })?.response?.status;
      if (status === 410) {
        router.replace("/(tabs)/leads");
      } else if (status === 409) {
        router.replace("/(tabs)/leads");
      }
      return null;
    } finally {
      setIsAccepting(false);
    }
  }, [assignmentId, router, setWhatsAppLink]);

  const rejectLead = useCallback(
    async (reason?: string): Promise<void> => {
      setIsRejecting(true);
      try {
        await api.post(`/roulette/reject/${assignmentId}`, reason != null ? { reason } : undefined);
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning);
        router.replace("/(tabs)/leads");
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 410 || status === 409) {
          router.replace("/(tabs)/leads");
        }
      } finally {
        setIsRejecting(false);
      }
    },
    [assignmentId, router]
  );

  return { acceptLead, rejectLead, isAccepting, isRejecting };
}
