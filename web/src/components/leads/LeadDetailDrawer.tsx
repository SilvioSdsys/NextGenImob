import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api } from "@/lib/api";
import type { BillingSubscriptionResponse } from "@/types/billing";
import { Sheet } from "../ui/Sheet";
import { Button } from "../ui/Button";
import { useNavigate } from "react-router-dom";
import type { LeadStage, LeadReveal } from "../../types/leads";
import { STAGE_CONFIG, SOURCE_LABELS } from "../../types/leads";
import { TemperatureBadge } from "./TemperatureBadge";
import { formatRelativeTime } from "../../lib/leads-utils";
import { useLeadDetail } from "../../hooks/useLeadDetail";
import { useLeadMutations } from "../../hooks/useLeadMutations";
import { LeadTagChips } from "./LeadTagChips";
import { LeadRevealContact } from "./LeadRevealContact";
import { LeadTimeline } from "./LeadTimeline";
import { LeadInteractionForm } from "./LeadInteractionForm";
import { LeadStageActions } from "./LeadStageActions";
import { STAGE_ORDER } from "../../types/leads";
import { LeadAITab } from "./LeadAITab";
import { useAuthStore } from "@/store/auth";
import type { Visit, VisitTipoLocal } from "@/types/visit";
import type { Proposal } from "@/types/proposal";
import { visitIsoToDatetimeLocalValue } from "@/lib/visit-utils";
import { VisitScheduleModal } from "./VisitScheduleModal";

interface LeadDetailDrawerProps {
  leadId: number | null;
  onClose: () => void;
  open: boolean;
  refetchLeads?: () => void;
}

export function LeadDetailDrawer({ leadId, onClose, open, refetchLeads }: LeadDetailDrawerProps) {
  const accessToken = useAuthStore((s) => s.accessToken);
  const [revealData, setRevealData] = useState<LeadReveal | null>(null);
  const [activeTab, setActiveTab] = useState<"resumo" | "timeline" | "notas" | "ia">("resumo");
  const [leadVisits, setLeadVisits] = useState<Visit[]>([]);
  const [leadProposals, setLeadProposals] = useState<Proposal[]>([]);
  const [showVisitModal, setShowVisitModal] = useState(false);
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  /** `null` = nova visita; número = edição da visita com esse id */
  const [visitEditId, setVisitEditId] = useState<number | null>(null);
  const [visitSaving, setVisitSaving] = useState(false);
  const [visitForm, setVisitForm] = useState({
    data_visita: "",
    tipo_local: "stand",
    local: "",
    observacoes: "",
  });
  const navigate = useNavigate();

  const { data: subscription } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 120_000,
    enabled: Boolean(accessToken),
    retry: false,
  });
  const showAiTab = subscription?.features_enabled?.includes("analytics_ai") ?? false;

  useEffect(() => {
    if (!open || !leadId) setRevealData(null);
  }, [open, leadId]);

  useEffect(() => {
    if (!open || !leadId) return;
    let cancelled = false;
    const loadExtra = async () => {
      try {
        const [vRes, pRes] = await Promise.all([
          api.get<Visit[]>(`/leads/${leadId}/visits`),
          api.get<{ items?: Proposal[] } | Proposal[]>(`/proposals/?lead_id=${leadId}&page_size=5`),
        ]);
        if (cancelled) return;
        setLeadVisits(Array.isArray(vRes.data) ? vRes.data : []);
        const pData = pRes.data;
        setLeadProposals(Array.isArray(pData) ? pData : (pData.items ?? []));
      } catch {
        if (!cancelled) {
          setLeadVisits([]);
          setLeadProposals([]);
        }
      }
    };
    void loadExtra();
    return () => {
      cancelled = true;
    };
  }, [open, leadId]);

  useEffect(() => {
    if (activeTab === "ia" && !showAiTab) setActiveTab("resumo");
  }, [activeTab, showAiTab]);

  const { lead, isLoading, error, refetch } = useLeadDetail(leadId);
  const {
    updateStage,
    createInteraction,
    revealContact,
    reassignLead,
    loading: mutLoading,
  } = useLeadMutations(refetchLeads, refetch);

  const handleReveal = async () => {
    if (!leadId) return;
    const data = await revealContact(leadId);
    if (data) setRevealData(data);
  };

  const nextVisit = leadVisits
    .filter((v) => v.status === "agendada" || v.status === "remarcada")
    .sort((a, b) => new Date(a.data_visita).getTime() - new Date(b.data_visita).getTime())[0];

  function openNewVisitModal() {
    setShowScheduleModal(true);
  }

  function openEditVisitModal(v: Visit) {
    setVisitEditId(v.id);
    setVisitForm({
      data_visita: visitIsoToDatetimeLocalValue(v.data_visita),
      tipo_local: (v.tipo_local ?? "stand") as VisitTipoLocal,
      local: v.local ?? "",
      observacoes: v.observacoes ?? "",
    });
    setShowVisitModal(true);
  }

  function closeVisitModal() {
    setShowVisitModal(false);
    setVisitEditId(null);
    setVisitForm({ data_visita: "", tipo_local: "stand", local: "", observacoes: "" });
  }

  async function refreshVisits() {
    if (!lead) return;
    try {
      const vRes = await api.get<Visit[]>(`/leads/${lead.id}/visits`);
      setLeadVisits(Array.isArray(vRes.data) ? vRes.data : []);
    } catch {
      // refresh auxiliar
    }
  }

  async function saveVisit() {
    if (!lead || !visitForm.data_visita) return;
    setVisitSaving(true);
    try {
      const dt = new Date(visitForm.data_visita);
      if (dt.getTime() < Date.now()) {
        alert("A data/hora da visita não pode estar no passado.");
        return;
      }
      if (visitEditId != null) {
        await api.patch(`/visits/${visitEditId}`, {
          data_visita: dt.toISOString(),
          tipo_local: visitForm.tipo_local,
          local: visitForm.local || null,
          observacoes: visitForm.observacoes || null,
        });
      } else {
        await api.post("/visits/", {
          lead_id: lead.id,
          owner_id: lead.owner_id ?? useAuthStore.getState().user?.user_id ?? 0,
          development_id: lead.development_id,
          data_visita: dt.toISOString(),
          tipo_local: visitForm.tipo_local,
          local: visitForm.local,
          observacoes: visitForm.observacoes,
        });
      }
      closeVisitModal();
      await refreshVisits();
      try {
        await refetch();
        refetchLeads?.();
      } catch {
        // não bloquear UX por refresh auxiliar
      }
    } catch (e: unknown) {
      const detail =
        (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      const msg =
        typeof detail === "string"
          ? detail
          : Array.isArray(detail) && detail[0] && typeof detail[0] === "object" && "msg" in detail[0]
          ? String((detail[0] as { msg: unknown }).msg)
          : "Não foi possível agendar a visita.";
      alert(msg);
    } finally {
      setVisitSaving(false);
    }
  }

  if (!open) return null;

  return (
    <Sheet
      open={open}
      onOpenChange={(o) => !o && onClose()}
      side="right"
      className="w-[480px] max-w-none sm:w-[540px]"
    >
      <div className="flex h-full min-h-[400px] flex-col">
        <header className="flex items-start justify-between border-b p-4">
          <div>
            {isLoading && lead && <p className="text-xs text-slate-500">Atualizando...</p>}
            {isLoading && !lead && <p className="text-slate-500">Carregando...</p>}
            {error && !lead && <p className="text-red-600">Erro ao carregar lead.</p>}
            {lead && (
              <>
                <h2 className="text-lg font-semibold">{lead.name}</h2>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-500">
                  <TemperatureBadge temperature={lead.score_label} />
                  <span>{SOURCE_LABELS[lead.source] ?? lead.source}</span>
                  <span>{formatRelativeTime(lead.created_at)}</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {STAGE_ORDER.map((s) => (
                    <span
                      key={s}
                      className={`rounded px-1.5 py-0.5 text-xs ${
                        lead.stage === s ? STAGE_CONFIG[s].badgeColor : "bg-slate-100 text-slate-500"
                      }`}
                    >
                      {STAGE_CONFIG[s].label}
                    </span>
                  ))}
                </div>
              </>
            )}
          </div>
          <Button variant="ghost" size="sm" onClick={onClose}>
            <X className="h-5 w-5" />
          </Button>
        </header>

        {lead && (
          <>
            <div className="flex flex-wrap border-b">
              {(["resumo", "timeline", "notas"] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  className={`px-4 py-2 text-sm font-medium ${
                    activeTab === tab ? "border-b-2 border-slate-900 text-slate-900" : "text-slate-500"
                  }`}
                  onClick={() => setActiveTab(tab)}
                >
                  {tab === "resumo" && "Resumo"}
                  {tab === "timeline" && "Timeline"}
                  {tab === "notas" && "Notas"}
                </button>
              ))}
              {showAiTab && (
                <button
                  type="button"
                  className={`px-4 py-2 text-sm font-medium ${
                    activeTab === "ia" ? "border-b-2 border-slate-900 text-slate-900" : "text-slate-500"
                  }`}
                  onClick={() => setActiveTab("ia")}
                >
                  IA
                </button>
              )}
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {activeTab === "resumo" && (
                <div className="space-y-3">
                  <LeadTagChips tags={lead.tags ?? []} />
                  <div>
                    <span className="text-sm text-slate-600">📞 </span>
                    <LeadRevealContact
                      type="phone"
                      maskedLabel={lead.phone_masked ?? "—"}
                      reveal={revealData}
                      onReveal={handleReveal}
                      loading={mutLoading}
                    />
                  </div>
                  <div>
                    <span className="text-sm text-slate-600">📧 </span>
                    <LeadRevealContact
                      type="email"
                      maskedLabel={lead.email_masked ?? "—"}
                      reveal={revealData}
                      onReveal={handleReveal}
                      loading={mutLoading}
                    />
                  </div>
                  {(lead.utm_source || lead.utm_medium || lead.utm_campaign) && (
                    <p className="text-sm text-slate-500">
                      UTM: {lead.utm_source ?? ""} / {lead.utm_medium ?? ""} / {lead.utm_campaign ?? ""}
                    </p>
                  )}

                  <div className="rounded-lg border border-blue-200 bg-blue-50 p-3">
                    <p className="mb-2 text-sm font-semibold text-slate-800">📅 Próxima Visita</p>
                    {nextVisit ? (
                      <div className="space-y-2 text-sm text-blue-700">
                        <p>{new Date(nextVisit.data_visita).toLocaleString("pt-BR")}</p>
                        <p>
                          {(nextVisit.tipo_local ?? "local").replace("_", " ")} — {nextVisit.local ?? "Sem local informado"}
                        </p>
                        <div className="flex gap-2">
                          <Button size="sm" variant="outline" onClick={() => openEditVisitModal(nextVisit)}>
                            Editar
                          </Button>
                          <Button
                            size="sm"
                            variant="destructive"
                            onClick={async () => {
                              await api.patch(`/visits/${nextVisit.id}/status`, { status: "cancelada" });
                              await refreshVisits();
                            }}
                          >
                            Cancelar
                          </Button>
                          <Button
                            size="sm"
                            onClick={async () => {
                              await api.patch(`/visits/${nextVisit.id}/status`, { status: "realizada" });
                              await refreshVisits();
                              await refetch();
                              refetchLeads?.();
                            }}
                          >
                            Marcar realizada
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <div className="space-y-2 text-sm text-slate-500">
                        <p>Nenhuma visita agendada</p>
                        <Button size="sm" onClick={() => openNewVisitModal()}>
                          + Agendar Visita
                        </Button>
                      </div>
                    )}
                  </div>

                  <div className="rounded-md border border-slate-200 bg-white p-3">
                    <p className="mb-2 text-sm font-semibold text-slate-800">Propostas ({leadProposals.length})</p>
                    <div className="space-y-1 text-sm">
                      {leadProposals.length === 0 && <p className="text-slate-500">Nenhuma proposta.</p>}
                      {leadProposals.slice(0, 5).map((p) => (
                        <div key={p.id} className="flex items-center justify-between">
                          <span className="truncate text-slate-600">
                            {(p.numero_proposta ?? `PROP-${p.id}`)} · R$ {Number(p.total_value || 0).toLocaleString("pt-BR")}
                          </span>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              className="text-xs text-blue-600 hover:underline"
                              onClick={() => navigate("/propostas")}
                            >
                              Ver
                            </button>
                            {p.status === "draft" && (
                              <button
                                type="button"
                                className="text-xs text-red-600 hover:underline"
                                onClick={async () => {
                                  await api.post(`/proposals/${p.id}/cancel`);
                                  const pRes = await api.get<{ items?: Proposal[] } | Proposal[]>(`/proposals/?lead_id=${lead.id}&page_size=5`);
                                  const pData = pRes.data;
                                  setLeadProposals(Array.isArray(pData) ? pData : (pData.items ?? []));
                                }}
                              >
                                Cancelar
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
              {activeTab === "timeline" && <LeadTimeline interactions={lead.interactions ?? []} />}
              {activeTab === "notas" && (
                <LeadInteractionForm
                  leadId={lead.id}
                  onSubmit={(data) => createInteraction(lead.id, data)}
                  loading={mutLoading}
                />
              )}
              {activeTab === "ia" && showAiTab && (
                <LeadAITab leadId={lead.id} ownerId={lead.owner_id} scoreLabel={lead.score_label} />
              )}
            </div>

            <footer className="border-t p-4">
              {lead.stage === "qualified" && (
                <div className="mb-3">
                  <Button className="w-full" onClick={openNewVisitModal}>
                    📅 Agendar Visita
                  </Button>
                </div>
              )}
              {(
                [
                  "qualified",
                  "visit_scheduled",
                  "visiting",
                  "proposal",
                  "negotiating",
                ] as string[]
              ).includes(lead.stage) &&
                lead.development_id != null && (
                  <div className="mb-3">
                    <Button
                      className="w-full"
                      onClick={() => navigate(`/propostas?lead_id=${lead.id}`)}
                    >
                      📋 Criar Proposta
                    </Button>
                  </div>
                )}
              <LeadStageActions
                lead={lead}
                onStageChange={(newStage) => updateStage(lead.id, lead.stage as LeadStage, newStage)}
                onReassign={(id) => reassignLead(lead.id, id)}
                loading={mutLoading}
              />
            </footer>
          </>
        )}

        {showVisitModal && lead && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-black/40 p-4">
            <div className="w-full max-w-md rounded-lg bg-white p-4 shadow-xl">
              <h3 className="mb-3 text-base font-semibold">
                {visitEditId != null ? "Editar visita" : "Agendar visita"}
              </h3>
              <div className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Data e hora</label>
                  <input
                    type="datetime-local"
                    value={visitForm.data_visita}
                    onChange={(e) => setVisitForm((p) => ({ ...p, data_visita: e.target.value }))}
                    className="w-full rounded border px-2 py-2 text-sm"
                    min={new Date().toISOString().slice(0, 16)}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Tipo de local</label>
                  <select
                    value={visitForm.tipo_local}
                    onChange={(e) => setVisitForm((p) => ({ ...p, tipo_local: e.target.value }))}
                    className="w-full rounded border px-2 py-2 text-sm"
                  >
                    <option value="stand">Stand de Vendas</option>
                    <option value="apartamento_modelo">Apartamento Modelo</option>
                    <option value="terreno">Terreno</option>
                    <option value="online">Online</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Local</label>
                  <input
                    value={visitForm.local}
                    onChange={(e) => setVisitForm((p) => ({ ...p, local: e.target.value }))}
                    className="w-full rounded border px-2 py-2 text-sm"
                    placeholder="Endereço ou link"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Observações</label>
                  <textarea
                    value={visitForm.observacoes}
                    onChange={(e) => setVisitForm((p) => ({ ...p, observacoes: e.target.value }))}
                    className="w-full rounded border px-2 py-2 text-sm"
                    rows={3}
                  />
                </div>
              </div>
              <div className="mt-4 flex justify-end gap-2">
                <Button size="sm" variant="outline" onClick={() => closeVisitModal()}>
                  Fechar
                </Button>
                <Button size="sm" onClick={() => void saveVisit()} disabled={visitSaving}>
                  {visitSaving ? "Salvando..." : visitEditId != null ? "Atualizar" : "Salvar"}
                </Button>
              </div>
            </div>
          </div>
        )}
        {lead && (
          <VisitScheduleModal
            leadId={lead.id}
            open={showScheduleModal}
            onClose={() => setShowScheduleModal(false)}
            onSaved={async () => {
              setShowScheduleModal(false);
              await refreshVisits();
              await refetch();
              refetchLeads?.();
            }}
          />
        )}
      </div>
    </Sheet>
  );
}
