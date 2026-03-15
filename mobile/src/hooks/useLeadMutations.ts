import { useCallback } from "react";
import { api } from "../lib/api";
import type { Lead, LeadStage, LeadReveal } from "../types/leads";
import type { AudioUploadResponse } from "../types/leads";

export function useLeadMutations(refetchDetail?: () => void) {
  const updateStage = useCallback(
    async (leadId: number, newStage: LeadStage): Promise<Lead | null> => {
      const { data } = await api.patch<Lead>(`/leads/${leadId}/stage`, { new_stage: newStage });
      refetchDetail?.();
      return data;
    },
    [refetchDetail]
  );

  const revealContact = useCallback(
    async (leadId: number): Promise<LeadReveal | null> => {
      const { data } = await api.patch<LeadReveal>(`/leads/${leadId}/reveal-contact`);
      refetchDetail?.();
      return data;
    },
    [refetchDetail]
  );

  const createInteraction = useCallback(
    async (
      leadId: number,
      payload: { type: string; body?: string; metadata?: Record<string, unknown> }
    ) => {
      await api.post(`/leads/${leadId}/interactions`, payload);
      refetchDetail?.();
    },
    [refetchDetail]
  );

  const uploadAudio = useCallback(
    async (
      leadId: number,
      uri: string,
      onProgress?: (p: number) => void
    ): Promise<AudioUploadResponse> => {
      const formData = new FormData();
      formData.append("audio", {
        uri,
        name: "audio.m4a",
        type: "audio/m4a",
      } as unknown as Blob);
      const { data } = await api.post<AudioUploadResponse>(
        `/leads/${leadId}/interactions/audio`,
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" },
          onUploadProgress: (e) => {
            if (e.total && e.total > 0) {
              onProgress?.(Math.round((e.loaded / e.total) * 100));
            }
          },
        }
      );
      refetchDetail?.();
      return data;
    },
    [refetchDetail]
  );

  const updateLeadTags = useCallback(
    async (leadId: number, tags: string[]) => {
      await api.patch(`/leads/${leadId}`, { tags });
      refetchDetail?.();
    },
    [refetchDetail]
  );

  const reassignLead = useCallback(
    async (leadId: number, newOwnerId: number) => {
      await api.post(`/leads/${leadId}/reassign`, null, { params: { new_owner_id: newOwnerId } });
      refetchDetail?.();
    },
    [refetchDetail]
  );

  return {
    updateStage,
    revealContact,
    createInteraction,
    uploadAudio,
    updateLeadTags,
    reassignLead,
  };
}
