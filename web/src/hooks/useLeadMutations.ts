import { useCallback, useState } from "react";
import { api } from "../lib/api";
import { useLeadsStore } from "../store/leads";
import type { Lead, LeadStage, LeadReveal, LeadInteraction } from "../types/leads";
import { isStageTransitionAllowed } from "../lib/leads-utils";

type ToastFn = (msg: string, type?: "success" | "error") => void;

let toastFn: ToastFn = (msg) => console.log(msg);
export function setLeadToast(fn: ToastFn) {
  toastFn = fn;
}
export function leadToast(msg: string, type?: "success" | "error") {
  toastFn(msg, type);
}

/** Extrai mensagem de erro da resposta da API (detail pode ser string ou lista de validação). */
function getApiErrorMessage(e: unknown): string {
  if (!e || typeof e !== "object" || !("response" in e)) return "Erro ao atualizar stage";
  const res = (e as { response?: { data?: { detail?: unknown }; status?: number } }).response;
  if (!res?.data) return "Erro ao atualizar stage";
  const detail = res.data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    const msg = first && typeof first === "object" && "msg" in first ? String((first as { msg: unknown }).msg) : null;
    if (msg) return msg;
  }
  return "Erro ao atualizar stage";
}

export function useLeadMutations(refetchLeads?: () => void, refetchDetail?: () => void) {
  const [loading, setLoading] = useState(false);
  const {
    moveLeadOptimistic,
    rollbackMove,
    updateLeadInStore,
    removeLeadFromStore,
    closeDrawer,
  } = useLeadsStore();

  const updateStage = useCallback(
    async (leadId: number, fromStage: LeadStage, toStage: LeadStage) => {
      if (!isStageTransitionAllowed(fromStage, toStage)) {
        toastFn(`Não é possível mover de ${fromStage} para ${toStage}`, "error");
        return;
      }
      moveLeadOptimistic(leadId, fromStage, toStage);
      setLoading(true);
      try {
        const res = await api.patch<Lead>(`/leads/${leadId}/stage`, { new_stage: toStage });
        updateLeadInStore(res.data);
        toastFn("Stage atualizado");
      } catch (e) {
        rollbackMove(leadId, fromStage, toStage);
        if (import.meta.env.DEV) console.error("[updateStage]", e);
        toastFn(getApiErrorMessage(e), "error");
      } finally {
        setLoading(false);
      }
    },
    [moveLeadOptimistic, rollbackMove, updateLeadInStore]
  );

  const updateLead = useCallback(
    async (leadId: number, data: { name?: string; tags?: string[]; fgts?: boolean; investor?: boolean; notes?: string }) => {
      setLoading(true);
      try {
        const res = await api.patch<Lead>(`/leads/${leadId}`, data);
        updateLeadInStore(res.data);
        toastFn("Lead atualizado");
        refetchDetail?.();
      } catch (e) {
        toastFn("Erro ao atualizar lead", "error");
      } finally {
        setLoading(false);
      }
    },
    [updateLeadInStore, refetchDetail]
  );

  const createInteraction = useCallback(
    async (leadId: number, data: { type: string; body?: string; metadata?: Record<string, unknown> }) => {
      setLoading(true);
      try {
        await api.post<LeadInteraction>(`/leads/${leadId}/interactions`, data);
        toastFn("Interação registrada");
        refetchDetail?.();
      } catch (e) {
        toastFn("Erro ao registrar interação", "error");
      } finally {
        setLoading(false);
      }
    },
    [refetchDetail]
  );

  const revealContact = useCallback(
    async (leadId: number): Promise<LeadReveal | null> => {
      setLoading(true);
      try {
        const res = await api.patch<LeadReveal>(`/leads/${leadId}/reveal-contact`);
        refetchDetail?.();
        return res.data;
      } catch (e) {
        toastFn("Erro ao revelar contato", "error");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refetchDetail]
  );

  const reassignLead = useCallback(
    async (leadId: number, newOwnerId: number) => {
      setLoading(true);
      try {
        const res = await api.post<Lead>(`/leads/${leadId}/reassign`, null, {
          params: { new_owner_id: newOwnerId },
        });
        updateLeadInStore(res.data);
        toastFn("Lead reatribuído");
        refetchLeads?.();
        refetchDetail?.();
      } catch (e) {
        toastFn("Erro ao reatribuir", "error");
      } finally {
        setLoading(false);
      }
    },
    [updateLeadInStore, refetchLeads, refetchDetail]
  );

  const deleteLead = useCallback(
    async (leadId: number, options?: { onSuccess?: () => void }) => {
      setLoading(true);
      try {
        await api.delete(`/leads/${leadId}`);
        removeLeadFromStore(leadId);
        closeDrawer();
        toastFn("Lead removido");
        refetchLeads?.();
        options?.onSuccess?.();
      } catch (e) {
        const msg = e && typeof e === "object" && "response" in e && (e as { response?: { data?: { detail?: string } } }).response?.data?.detail;
        toastFn(msg && typeof msg === "string" ? msg : "Erro ao remover", "error");
      } finally {
        setLoading(false);
      }
    },
    [removeLeadFromStore, closeDrawer, refetchLeads]
  );

  return {
    loading,
    updateStage,
    updateLead,
    createInteraction,
    revealContact,
    reassignLead,
    deleteLead,
  };
}
