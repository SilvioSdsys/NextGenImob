import { useEffect, useRef, useState, useCallback } from "react";
import { api } from "../lib/api";
import type { LeadDetail } from "../types/leads";

const POLL_INTERVAL_MS = 10_000;

export function useLeadDetail(leadId: number | null) {
  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const refetchRef = useRef<(() => void) | null>(null);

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
      setLead(null);
    } finally {
      setIsLoading(false);
    }
  }, [leadId]);

  refetchRef.current = refetch;

  useEffect(() => {
    refetch();
  }, [refetch]);

  useEffect(() => {
    if (leadId == null) return;
    const id = setInterval(() => refetchRef.current?.(), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [leadId]);

  return { lead, isLoading, error, refetch };
}
