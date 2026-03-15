import { useEffect, useRef, useState, useCallback } from "react";
import { api } from "../lib/api";
import { useLeadsStore } from "../store/leads";
import type { LeadFiltersState, PaginatedLeads } from "../types/leads";

const POLL_INTERVAL_MS = 30_000;

/** Mensagem clara a partir do erro da API (status, CORS, timeout, etc.). */
function getLeadsErrorMessage(e: unknown): string {
  if (!e || typeof e !== "object") return "Erro ao carregar leads.";
  const err = e as { response?: { status?: number; data?: { detail?: unknown } }; message?: string; code?: string };
  const status = err.response?.status;
  const detail = err.response?.data?.detail;
  const msg = typeof detail === "string" ? detail : Array.isArray(detail) && detail[0]?.msg ? String(detail[0].msg) : "";
  if (status === 401) return "Não autenticado. Faça login novamente.";
  if (status === 403) return "Sem permissão para ver leads.";
  if (status === 500) return "Erro no servidor. Veja o log do backend.";
  if (status != null) return `Erro ${status}${msg ? ": " + msg : ""}.`;
  if (err.message === "Network Error") return "Erro de rede. Backend em http://localhost:8000? CORS?";
  if (err.code === "ECONNABORTED" || (err.message && err.message.includes("timeout")))
    return "A requisição demorou demais (timeout). Backend lento ou inacessível — confira se está em http://localhost:8000.";
  return err.message ? String(err.message) : "Erro ao carregar leads.";
}

function buildSearchParams(filters: LeadFiltersState, page: number, pageSize: number): URLSearchParams {
  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("page_size", String(pageSize));
  params.set("order_by", filters.order_by);
  params.set("order_dir", filters.order_dir);
  filters.stage.forEach((s) => params.append("stage", s));
  filters.source.forEach((s) => params.append("source", s));
  filters.score_label.forEach((s) => params.append("score_label", s));
  filters.tags.forEach((t) => params.append("tags", t));
  if (filters.owner_id != null) params.set("owner_id", String(filters.owner_id));
  if (filters.development_id != null) params.set("development_id", String(filters.development_id));
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);
  if (filters.search) params.set("search", filters.search);
  return params;
}

export function useLeads(
  filters: LeadFiltersState,
  page: number,
  pageSize: number,
  options?: { onNewLead?: (lead: import("../types/leads").Lead) => void }
) {
  const [data, setData] = useState<PaginatedLeads | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const setLeads = useLeadsStore((s) => s.setLeads);
  const onNewLeadRef = useRef(options?.onNewLead);
  onNewLeadRef.current = options?.onNewLead;
  const filtersRef = useRef(filters);
  filtersRef.current = filters;

  const filtersKey = JSON.stringify(filters);

  const refetch = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const params = buildSearchParams(filtersRef.current, page, pageSize);
      const res = await api.get<PaginatedLeads>(`/leads/?${params.toString()}`, {
        timeout: 15_000,
      });
      setData(res.data);
      setLeads(res.data.items ?? []);
    } catch (e) {
      setError(new Error(getLeadsErrorMessage(e)));
      setLeads([]);
      setData(null);
    } finally {
      setIsLoading(false);
    }
  }, [filtersKey, page, pageSize, setLeads]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  useEffect(() => {
    const id = setInterval(refetch, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [refetch]);

  return { data, isLoading, error, refetch };
}
