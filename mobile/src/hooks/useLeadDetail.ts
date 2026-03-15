import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { LeadDetail } from "../types/leads";

const STALE_MS = 10_000;
const REFETCH_INTERVAL = 10_000;
const REFETCH_FAST = 5_000;

export function useLeadDetail(leadId: number | null, hasPendingTranscription?: boolean) {
  const query = useQuery({
    queryKey: ["lead", leadId],
    queryFn: () => api.get<LeadDetail>(`/leads/${leadId}`).then((r) => r.data),
    enabled: leadId != null && leadId > 0,
    staleTime: STALE_MS,
    refetchInterval: hasPendingTranscription ? REFETCH_FAST : REFETCH_INTERVAL,
  });

  return {
    lead: query.data,
    isLoading: query.isLoading,
    error: query.error,
    refetch: query.refetch,
  };
}
