import { useState, useEffect, useRef } from "react";
import { Search, X } from "lucide-react";
import { useAuthStore } from "../../store/auth";
import type { LeadFiltersState, LeadStage, LeadSource, ScoreLabel } from "../../types/leads";
import { STAGE_CONFIG, SOURCE_LABELS, SCORE_CONFIG } from "../../types/leads";

interface LeadFiltersProps {
  filters: LeadFiltersState;
  setFilter: <K extends keyof LeadFiltersState>(key: K, value: LeadFiltersState[K]) => void;
  resetFilters: () => void;
  hasActiveFilters: boolean;
  total: number;
  pageSize: number;
  page: number;
}

export function LeadFilters({
  filters,
  setFilter,
  resetFilters,
  hasActiveFilters,
  total,
  pageSize,
  page,
}: LeadFiltersProps) {
  const [searchInput, setSearchInput] = useState(filters.search);
  const canSeeOwnerFilter = useAuthStore((s) => s.hasPermission?.("leads:reassign") ?? false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => setFilter("search", searchInput), 400);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [searchInput, setFilter]);

  useEffect(() => setSearchInput(filters.search), [filters.search]);

  const displayCount = Math.min(page * pageSize, total);

  const inputBaseStyle: React.CSSProperties = {
    padding: "8px 12px",
    borderRadius: "var(--radius-md)",
    border: "1px solid var(--color-border)",
    background: "var(--color-surface)",
    fontSize: "14px",
    color: "var(--color-text-primary)",
    outline: "none",
    transition: "border-color 0.15s ease, box-shadow 0.15s ease",
  };

  return (
    <div style={{ marginBottom: 16 }}>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 8,
        }}
      >
        <div
          style={{
            position: "relative",
            flex: 1,
            minWidth: 200,
            maxWidth: 320,
          }}
        >
          <Search
            size={16}
            style={{
              position: "absolute",
              left: 12,
              top: "50%",
              transform: "translateY(-50%)",
              color: "var(--color-text-muted)",
              pointerEvents: "none",
            }}
          />
          <input
            type="text"
            placeholder="Buscar..."
            style={{
              ...inputBaseStyle,
              width: "100%",
              paddingLeft: 36,
              boxSizing: "border-box",
            }}
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            onFocus={(e) => {
              e.target.style.borderColor = "var(--color-primary-500)";
              e.target.style.boxShadow = "0 0 0 3px rgba(59,130,246,0.1)";
            }}
            onBlur={(e) => {
              e.target.style.borderColor = "var(--color-border)";
              e.target.style.boxShadow = "none";
            }}
          />
        </div>
        <select
          style={inputBaseStyle}
          value={filters.stage[0] ?? ""}
          onChange={(e) => setFilter("stage", e.target.value ? [e.target.value as LeadStage] : [])}
        >
          <option value="">Stage</option>
          {(Object.entries(STAGE_CONFIG) as [LeadStage, typeof STAGE_CONFIG.new][]).map(([k, v]) => (
            <option key={k} value={k}>{v.label}</option>
          ))}
        </select>
        <select
          style={inputBaseStyle}
          value={filters.source[0] ?? ""}
          onChange={(e) => setFilter("source", e.target.value ? [e.target.value as LeadSource] : [])}
        >
          <option value="">Origem</option>
          {(Object.entries(SOURCE_LABELS) as [LeadSource, string][]).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <select
          style={inputBaseStyle}
          value={filters.score_label[0] ?? ""}
          onChange={(e) => setFilter("score_label", e.target.value ? [e.target.value as ScoreLabel] : [])}
        >
          <option value="">Temperatura</option>
          {(Object.entries(SCORE_CONFIG) as [ScoreLabel, { label: string }][]).map(([k, v]) => (
            <option key={k} value={k}>{v.label}</option>
          ))}
        </select>
        {canSeeOwnerFilter && (
          <input
            type="number"
            placeholder="Responsável ID"
            style={{ ...inputBaseStyle, width: 112 }}
            value={filters.owner_id ?? ""}
            onChange={(e) => setFilter("owner_id", e.target.value ? parseInt(e.target.value, 10) : null)}
          />
        )}
        {hasActiveFilters && (
          <button
            type="button"
            onClick={resetFilters}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              padding: "6px 12px",
              borderRadius: "var(--radius-md)",
              border: "none",
              background: "transparent",
              fontSize: "13px",
              fontWeight: 500,
              color: "var(--color-text-secondary)",
              cursor: "pointer",
            }}
          >
            <X size={14} /> Limpar filtros
          </button>
        )}
        <span
          style={{
            marginLeft: "auto",
            fontSize: "13px",
            color: "var(--color-text-muted)",
          }}
        >
          Mostrando {displayCount} de {total} leads
        </span>
      </div>
    </div>
  );
}
