import { useState, useEffect } from "react";
import { X } from "lucide-react";
import { Sheet } from "../ui/Sheet";
import { Button } from "../ui/Button";
import type { LeadStage, LeadReveal } from "../../types/leads";
import { STAGE_CONFIG, SCORE_CONFIG, SOURCE_LABELS } from "../../types/leads";
import { formatRelativeTime } from "../../lib/leads-utils";
import { useLeadDetail } from "../../hooks/useLeadDetail";
import { useLeadMutations } from "../../hooks/useLeadMutations";
import { LeadTagChips } from "./LeadTagChips";
import { LeadRevealContact } from "./LeadRevealContact";
import { LeadTimeline } from "./LeadTimeline";
import { LeadInteractionForm } from "./LeadInteractionForm";
import { LeadStageActions } from "./LeadStageActions";
import { STAGE_ORDER } from "../../types/leads";

interface LeadDetailDrawerProps {
  leadId: number | null;
  onClose: () => void;
  open: boolean;
  refetchLeads?: () => void;
}

export function LeadDetailDrawer({ leadId, onClose, open, refetchLeads }: LeadDetailDrawerProps) {
  const [revealData, setRevealData] = useState<LeadReveal | null>(null);
  const [activeTab, setActiveTab] = useState<"resumo" | "timeline" | "notas">("resumo");

  useEffect(() => {
    if (!open || !leadId) setRevealData(null);
  }, [open, leadId]);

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

  if (!open) return null;

  return (
    <Sheet open={open} onOpenChange={(o) => !o && onClose()} side="right">
      <div className="flex h-full flex-col">
        <header className="flex items-start justify-between border-b p-4">
          <div>
            {isLoading && <p className="text-slate-500">Carregando...</p>}
            {error && <p className="text-red-600">Erro ao carregar lead.</p>}
            {lead && (
              <>
                <h2 className="text-lg font-semibold">{lead.name}</h2>
                <div className="mt-1 flex items-center gap-2 text-sm text-slate-500">
                  <span className={SCORE_CONFIG[lead.score_label as keyof typeof SCORE_CONFIG]?.color ?? ""}>
                    {lead.score_label && (SCORE_CONFIG[lead.score_label]?.label ?? lead.score_label)}
                  </span>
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
            <div className="flex border-b">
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
            </div>

            <footer className="border-t p-4">
              <LeadStageActions
                lead={lead}
                onStageChange={(newStage) => updateStage(lead.id, lead.stage as LeadStage, newStage)}
                onReassign={(id) => reassignLead(lead.id, id)}
                loading={mutLoading}
              />
            </footer>
          </>
        )}
      </div>
    </Sheet>
  );
}
