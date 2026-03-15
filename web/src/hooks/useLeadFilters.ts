import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import type { LeadFiltersState, LeadStage, LeadSource, ScoreLabel } from "../types/leads";

const DEFAULT: LeadFiltersState = {
  stage: [],
  source: [],
  score_label: [],
  tags: [],
  owner_id: null,
  development_id: null,
  date_from: null,
  date_to: null,
  search: "",
  without_contact_hours: null,
  order_by: "created_at",
  order_dir: "desc",
};

function parseNumber(param: string | null): number | null {
  if (param == null || param === "") return null;
  const n = parseInt(param, 10);
  return Number.isNaN(n) ? null : n;
}

export function useLeadFilters(): {
  filters: LeadFiltersState;
  setFilter: <K extends keyof LeadFiltersState>(key: K, value: LeadFiltersState[K]) => void;
  resetFilters: () => void;
  hasActiveFilters: boolean;
  page: number;
  pageSize: number;
  setPage: (p: number) => void;
  setPageSize: (p: number) => void;
} {
  const [searchParams, setSearchParams] = useSearchParams();

  const filters: LeadFiltersState = useMemo(() => {
    const stage = searchParams.getAll("stage") as LeadStage[];
    const source = searchParams.getAll("source") as LeadSource[];
    const score_label = searchParams.getAll("score_label") as ScoreLabel[];
    const tags = searchParams.getAll("tags");
    return {
      stage: stage.length ? stage : DEFAULT.stage,
      source: source.length ? source : DEFAULT.source,
      score_label: score_label.length ? score_label : DEFAULT.score_label,
      tags: tags.length ? tags : DEFAULT.tags,
      owner_id: parseNumber(searchParams.get("owner_id")),
      development_id: parseNumber(searchParams.get("development_id")),
      date_from: searchParams.get("date_from"),
      date_to: searchParams.get("date_to"),
      search: searchParams.get("search") ?? DEFAULT.search,
      without_contact_hours: parseNumber(searchParams.get("without_contact_hours")),
      order_by: searchParams.get("order_by") ?? DEFAULT.order_by,
      order_dir: (searchParams.get("order_dir") as "asc" | "desc") ?? DEFAULT.order_dir,
    };
  }, [searchParams]);

  const page = Math.max(1, parseInt(searchParams.get("page") ?? "1", 10) || 1);
  const pageSize = Math.max(1, Math.min(100, parseInt(searchParams.get("page_size") ?? "20", 10) || 20));

  const setFilter = useCallback(
    <K extends keyof LeadFiltersState>(key: K, value: LeadFiltersState[K]) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (key === "stage") {
          next.delete("stage");
          (value as LeadStage[]).forEach((v) => next.append("stage", v));
        } else if (key === "source") {
          next.delete("source");
          (value as LeadSource[]).forEach((v) => next.append("source", v));
        } else if (key === "score_label") {
          next.delete("score_label");
          (value as ScoreLabel[]).forEach((v) => next.append("score_label", v));
        } else if (key === "tags") {
          next.delete("tags");
          (value as string[]).forEach((v) => next.append("tags", v));
        } else if (value === null || value === "" || (Array.isArray(value) && value.length === 0)) {
          next.delete(key);
        } else {
          next.set(key, String(value));
        }
        next.set("page", "1");
        return next;
      }, { replace: true });
    },
    [setSearchParams]
  );

  const resetFilters = useCallback(() => {
    setSearchParams({ page: "1", page_size: String(pageSize) }, { replace: true });
  }, [setSearchParams, pageSize]);

  const hasActiveFilters = useMemo(() => {
    return (
      filters.stage.length > 0 ||
      filters.source.length > 0 ||
      filters.score_label.length > 0 ||
      filters.tags.length > 0 ||
      filters.owner_id != null ||
      filters.development_id != null ||
      (filters.date_from != null && filters.date_from !== "") ||
      (filters.date_to != null && filters.date_to !== "") ||
      filters.search !== "" ||
      filters.without_contact_hours != null ||
      filters.order_by !== DEFAULT.order_by ||
      filters.order_dir !== DEFAULT.order_dir
    );
  }, [filters]);

  const setPage = useCallback(
    (p: number) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("page", String(Math.max(1, p)));
        return next;
      });
    },
    [setSearchParams]
  );

  const setPageSize = useCallback(
    (size: number) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("page_size", String(Math.max(1, Math.min(100, size))));
        next.set("page", "1");
        return next;
      });
    },
    [setSearchParams]
  );

  return {
    filters,
    setFilter,
    resetFilters,
    hasActiveFilters,
    page,
    pageSize,
    setPage,
    setPageSize,
  };
}
