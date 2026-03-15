import { useInfiniteQuery } from "@tanstack/react-query";
import { useAuthStore } from "../store/auth";
import { api } from "../lib/api";
import type { Lead, LeadStage } from "../types/leads";
import type { PaginatedLeads } from "../types/leads";
import { getLeadsCache, setLeadsCache } from "../lib/mmkv";

const PAGE_SIZE = 30;
const STALE_MS = 30_000;
const GC_MS = 5 * 60 * 1000;

const LEADS_TIMEOUT_MS = 20_000;

function fetchLeadsPage(
  stage: LeadStage | "all",
  pageParam: number
): Promise<PaginatedLeads> {
  const params: Record<string, string | number> = {
    page: pageParam,
    page_size: PAGE_SIZE,
    order_by: "created_at",
    order_dir: "desc",
  };
  if (stage !== "all") params.stage = stage;
  return api
    .get<PaginatedLeads>("/leads/", { params, timeout: LEADS_TIMEOUT_MS })
    .then((r) => r.data);
}

export function useLeads(stage: LeadStage | "all") {
  const user = useAuthStore((s) => s.user);
  const userId = user?.user_id ?? 0;

  const query = useInfiniteQuery({
    queryKey: ["leads", stage, userId],
    queryFn: ({ pageParam }) => fetchLeadsPage(stage, pageParam as number),
    initialPageParam: 1,
    getNextPageParam: (last) =>
      last.page < last.pages ? last.page + 1 : undefined,
    staleTime: STALE_MS,
    gcTime: GC_MS,
    refetchOnWindowFocus: true,
    refetchInterval: 60_000,
    enabled: userId > 0,
  });

  const allLeads: Lead[] = query.data?.pages.flatMap((p) => p.items) ?? [];
  const total = query.data?.pages[0]?.total ?? 0;

  if (query.data && userId > 0) {
    try {
      setLeadsCache(stage, userId, JSON.stringify(query.data));
    } catch {
      // ignore
    }
  }

  return {
    leads: allLeads,
    total,
    isLoading: query.isLoading,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
    fetchNextPage: query.fetchNextPage,
    hasNextPage: query.hasNextPage,
    isFetchingNextPage: query.isFetchingNextPage,
  };
}

export function getLeadsFromCache(stage: string, userId: number): Lead[] {
  const raw = getLeadsCache(stage, userId);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    if (parsed?.pages) {
      return parsed.pages.flatMap((p: { items?: Lead[] }) => p.items ?? []);
    }
  } catch {
    // ignore
  }
  return [];
}
