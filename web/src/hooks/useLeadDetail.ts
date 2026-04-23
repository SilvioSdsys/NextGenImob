import { useEffect, useState, useCallback } from "react";
import { api } from "../lib/api";
import type { LeadDetail } from "../types/leads";

export function useLeadDetail(leadId: number | null) {
  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const refetch = useCallback(async () => {
    if (leadId == null) {
      setLead(null);
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const res = await api.get<LeadDetail>(`/leads/${leadId}`);
      setLead(res.data);
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    } finally {
      setIsLoading(false);
    }
  }, [leadId]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { lead, isLoading, error, refetch };
}
