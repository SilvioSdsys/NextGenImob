/**
 * Modal para escolher o lead antes de criar proposta a partir do espelho de vendas.
 */
import { useCallback, useEffect, useState } from "react";
import { ChevronRight } from "lucide-react";
import { Dialog } from "@/components/ui/Dialog";
import { api } from "@/lib/api";
import type { Lead, PaginatedLeads } from "@/types/leads";
import { STAGE_CONFIG, type LeadStage } from "@/types/leads";

const FUNNEL_STAGES: LeadStage[] = [
  "qualified",
  "visit_scheduled",
  "visiting",
  "proposal",
  "negotiating",
];

interface LeadSelectorModalProps {
  open: boolean;
  onSelect: (lead: Lead) => void;
  onCancel: () => void;
}

export function LeadSelectorModal({
  open,
  onSelect,
  onCancel,
}: LeadSelectorModalProps) {
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedSearch(search), 300);
    return () => window.clearTimeout(t);
  }, [search]);

  const fetchLeads = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      params.set("page", "1");
      params.set("page_size", "20");
      if (debouncedSearch.trim()) {
        params.set("search", debouncedSearch.trim());
      }
      for (const s of FUNNEL_STAGES) {
        params.append("stage", s);
      }
      const res = await api.get<PaginatedLeads>(`/leads/?${params.toString()}`);
      setLeads(res.data.items ?? []);
    } catch {
      setError("Não foi possível carregar os leads.");
      setLeads([]);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch]);

  useEffect(() => {
    if (open) {
      void fetchLeads();
    } else {
      setSearch("");
      setDebouncedSearch("");
      setLeads([]);
      setError(null);
    }
  }, [open, fetchLeads]);

  const stageLabel = (stage: string) =>
    STAGE_CONFIG[stage as LeadStage]?.label ?? stage;

  return (
    <Dialog
      open={open}
      onOpenChange={(isOpen) => {
        if (!isOpen) onCancel();
      }}
      title="Vincular Lead à Proposta"
    >
      <p className="mb-3 text-sm text-slate-600">
        Selecione o lead para o qual esta proposta será criada. Toda proposta deve
        estar vinculada a um lead.
      </p>

      <input
        type="search"
        placeholder="Buscar por nome..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="mb-2 w-full rounded border border-slate-300 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-blue-500"
        autoFocus
      />

      {loading && (
        <p className="py-4 text-center text-sm text-slate-500">Carregando...</p>
      )}
      {error && (
        <p className="rounded bg-red-50 p-2 text-center text-sm text-red-700">
          {error}
        </p>
      )}

      {!loading && !error && (
        <div className="mt-2 max-h-64 space-y-1 overflow-y-auto">
          {leads.map((lead) => (
            <button
              key={lead.id}
              type="button"
              onClick={() => onSelect(lead)}
              className="flex w-full items-center justify-between rounded px-3 py-2 text-left hover:bg-slate-100"
            >
              <div>
                <p className="font-medium text-slate-900">{lead.name}</p>
                <p className="text-sm text-slate-500">
                  {stageLabel(lead.stage)}
                  {lead.score_label != null
                    ? ` · ${lead.score_label}`
                    : ""}
                </p>
              </div>
              <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
            </button>
          ))}
          {leads.length === 0 && (
            <p className="py-4 text-center text-sm text-slate-500">
              Nenhum lead encontrado. Verifique o funil de leads.
            </p>
          )}
        </div>
      )}

      <button
        type="button"
        onClick={onCancel}
        className="mt-4 w-full rounded border border-slate-300 py-2 text-sm hover:bg-slate-50"
      >
        Cancelar
      </button>
    </Dialog>
  );
}
