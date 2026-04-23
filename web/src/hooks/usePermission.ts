import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { BillingSubscriptionResponse } from "@/types/billing";
import { useAuthStore } from "@/store/auth";

export function usePermission(permission: string): boolean {
  return useAuthStore((s) => s.hasPermission(permission));
}

export function useRole(role: string): boolean {
  return useAuthStore((s) => (s.user?.roles ?? []).includes(role));
}

/**
 * Feature flag do plano (ex.: analytics_ai) a partir de /billing/subscription.
 */
export function useHasFeature(feature: string): boolean {
  const accessToken = useAuthStore((s) => s.accessToken);
  const { data } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 120_000,
    enabled: Boolean(accessToken),
    retry: false,
  });
  return data?.features_enabled?.includes(feature) ?? false;
}
