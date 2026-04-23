import { useEffect, useMemo, useState } from "react";
import { CalendarDays } from "lucide-react";

import { api } from "@/lib/api";
import type { VisitSchedule } from "@/types/visitSchedule";
import { LeadDetailDrawer } from "@/components/leads/LeadDetailDrawer";

const STATUS_LABEL: Record<string, string> = {
  agendada: "Agendada",
  confirmada: "Confirmada",
  realizada: "Realizada",
  cancelada: "Cancelada",
  nao_compareceu: "Não compareceu",
  remarcada: "Remarcada",
};

const LOCAL_TIPO_LABELS: Record<string, string> = {
  empreendimento: "Empreendimento",
  apartamento_modelo: "Apartamento Modelo",
  terreno: "Terreno",
  escritorio: "Escritório",
  outro: "Outro local",
};

export default function AgendaPage() {
  const [filtros, setFiltros] = useState({
    data_inicio: new Date().toISOString().split("T")[0],
    data_fim: "",
    status: "",
    broker_id: "",
  });
  const [visitas, setVisitas] = useState<VisitSchedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<"lista" | "calendario">("lista");
  const [selectedLeadId, setSelectedLeadId] = useState<number | null>(null);

  async function fetchVisitas() {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filtros.data_inicio) params.set("data_inicio", filtros.data_inicio);
      if (filtros.data_fim) params.set("data_fim", filtros.data_fim);
      if (filtros.status) params.set("status", filtros.status);
      if (filtros.broker_id) params.set("broker_id", filtros.broker_id);
      const res = await api.get<VisitSchedule[]>(`/visit-schedules/?${params.toString()}`);
      setVisitas(Array.isArray(res.data) ? res.data : []);
    } finally {
      setLoading(false);
    }
  }

  async function cancelarVisita(visitId: number) {
    await api.delete(`/visit-schedules/${visitId}`);
    await fetchVisitas();
  }

  useEffect(() => {
    void fetchVisitas();
  }, []);

  const ordenadas = useMemo(
    () => [...visitas].sort((a, b) => new Date(a.data_visita).getTime() - new Date(b.data_visita).getTime()),
    [visitas]
  );

  const agrupadasPorDia = useMemo(() => {
    const map = new Map<string, VisitSchedule[]>();
    for (const v of ordenadas) {
      const k = v.data_visita;
      if (!map.has(k)) map.set(k, []);
      map.get(k)?.push(v);
    }
    return Array.from(map.entries());
  }, [ordenadas]);

  return (
    <div className="flex flex-col gap-6 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Agenda de Visitas</h1>
          <p className="mt-0.5 text-sm text-gray-500">
            {visitas.length} visita{visitas.length !== 1 ? "s" : ""} encontrada{visitas.length !== 1 ? "s" : ""}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setView("lista")}
            className={`rounded-lg px-3 py-1.5 text-sm ${view === "lista" ? "bg-blue-600 text-white" : "bg-gray-100"}`}
          >
            Lista
          </button>
          <button
            type="button"
            onClick={() => setView("calendario")}
            className={`rounded-lg px-3 py-1.5 text-sm ${view === "calendario" ? "bg-blue-600 text-white" : "bg-gray-100"}`}
          >
            Calendário
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 rounded-xl bg-gray-50 p-4">
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-500">De</label>
          <input
            type="date"
            value={filtros.data_inicio}
            onChange={(e) => setFiltros((f) => ({ ...f, data_inicio: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-500">Até</label>
          <input
            type="date"
            value={filtros.data_fim}
            onChange={(e) => setFiltros((f) => ({ ...f, data_fim: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-500">Status</label>
          <select
            value={filtros.status}
            onChange={(e) => setFiltros((f) => ({ ...f, status: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm"
          >
            <option value="">Todos</option>
            <option value="agendada">Agendada</option>
            <option value="realizada">Realizada</option>
            <option value="cancelada">Cancelada</option>
            <option value="remarcada">Remarcada</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-500">Responsável (ID)</label>
          <input
            value={filtros.broker_id}
            onChange={(e) => setFiltros((f) => ({ ...f, broker_id: e.target.value }))}
            className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm"
            placeholder="Ex: 3"
          />
        </div>
        <div className="flex items-end">
          <button type="button" onClick={() => void fetchVisitas()} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white">
            Aplicar filtros
          </button>
        </div>
      </div>

      {view === "lista" && (
        <div className="flex flex-col gap-3">
          {loading && <p className="text-sm text-gray-400">Carregando...</p>}
          {!loading && ordenadas.length === 0 && (
            <div className="py-12 text-center text-gray-400">
              <CalendarDays className="mx-auto mb-2 h-8 w-8" />
              <p>Nenhuma visita encontrada</p>
            </div>
          )}
          {ordenadas.map((v) => (
            <div key={v.id} className="flex items-start gap-4 rounded-xl border border-gray-200 bg-white p-4">
              <div className="flex-shrink-0 rounded-lg bg-blue-50 px-3 py-2 text-center">
                <p className="text-xs font-medium uppercase text-blue-500">
                  {new Date(`${v.data_visita}T00:00:00`).toLocaleDateString("pt-BR", { month: "short" })}
                </p>
                <p className="text-2xl font-bold text-blue-700">
                  {new Date(`${v.data_visita}T00:00:00`).toLocaleDateString("pt-BR", { day: "2-digit" })}
                </p>
              </div>
              <div className="min-w-0 flex-1">
                <div className="mb-1 flex items-center gap-2">
                  <p className="truncate font-medium text-gray-900">{v.lead_name ?? `Lead #${v.lead_id}`}</p>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">{STATUS_LABEL[v.status] ?? v.status}</span>
                </div>
                <p className="text-sm text-gray-500">
                  {String(v.hora_inicio).slice(0, 5)}
                  {v.hora_fim ? ` — ${String(v.hora_fim).slice(0, 5)}` : ""} ·{" "}
                  {LOCAL_TIPO_LABELS[v.local_tipo ?? "empreendimento"] ?? (v.local_tipo ?? "Local")}
                </p>
                {v.local_endereco && <p className="mt-0.5 text-xs text-gray-400">{v.local_endereco}</p>}
                {v.observacoes && <p className="mt-1 text-xs italic text-gray-400">{v.observacoes}</p>}
              </div>
              <div className="flex flex-shrink-0 flex-col gap-1">
                <button type="button" className="text-xs text-blue-600 hover:underline" onClick={() => setSelectedLeadId(v.lead_id)}>
                  Ver lead
                </button>
                {(v.status === "agendada" || v.status === "confirmada") && (
                  <button type="button" className="text-xs text-red-500 hover:underline" onClick={() => void cancelarVisita(v.id)}>
                    Cancelar
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {view === "calendario" && (
        <div className="rounded-xl border border-gray-200 bg-white p-4">
          {loading && <p className="text-sm text-gray-400">Carregando...</p>}
          {!loading &&
            agrupadasPorDia.map(([dia, arr]) => (
              <div key={dia} className="mb-4 border-b border-gray-100 pb-3 last:mb-0 last:border-none last:pb-0">
                <p className="mb-2 text-sm font-semibold text-gray-700">
                  {new Date(`${dia}T00:00:00`).toLocaleDateString("pt-BR", {
                    weekday: "long",
                    day: "2-digit",
                    month: "2-digit",
                    year: "numeric",
                  })}
                </p>
                <div className="space-y-1">
                  {arr.map((v) => (
                    <div key={v.id} className="flex items-center justify-between rounded-md bg-gray-50 px-3 py-2 text-sm">
                      <span>
                        {String(v.hora_inicio).slice(0, 5)} · {v.lead_name ?? `Lead #${v.lead_id}`}
                      </span>
                      <span className="text-xs text-slate-500">{STATUS_LABEL[v.status] ?? v.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          {!loading && agrupadasPorDia.length === 0 && <p className="text-sm text-gray-400">Sem visitas no período.</p>}
        </div>
      )}

      <LeadDetailDrawer
        leadId={selectedLeadId}
        open={selectedLeadId != null}
        onClose={() => setSelectedLeadId(null)}
      />
    </div>
  );
}

