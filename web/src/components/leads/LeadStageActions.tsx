import { useState } from "react";
import { Button } from "../ui/Button";
import type { LeadDetail, LeadStage } from "../../types/leads";
import { useAuthStore } from "../../store/auth";

interface LeadStageActionsProps {
  lead: LeadDetail;
  onStageChange: (newStage: LeadStage) => void;
  onReassign: (newOwnerId: number) => void;
  loading: boolean;
}

export function LeadStageActions({ lead, onStageChange, onReassign, loading }: LeadStageActionsProps) {
  const [showReassign, setShowReassign] = useState(false);
  const canReassign = useAuthStore((s) => s.hasPermission?.("leads:reassign") ?? false);
  const stage = lead.stage as LeadStage;

  if (stage === "won" || stage === "lost") {
    return (
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
        {stage === "won" ? "🏆 Lead ganho." : "✗ Lead perdido."}
      </div>
    );
  }

  return (
    <div className="flex flex-wrap gap-2 border-t pt-3">
      {stage === "new" && (
        <Button size="sm" onClick={() => onStageChange("contacted")} disabled={loading}>
          📞 Registrar Contato
        </Button>
      )}
      {stage === "contacted" && (
        <>
          <Button size="sm" variant="outline" onClick={() => onStageChange("qualified")} disabled={loading}>
            ✓ Qualificar Lead
          </Button>
          <Button size="sm" variant="destructive" onClick={() => onStageChange("lost")} disabled={loading}>
            ✗ Marcar como Perdido
          </Button>
        </>
      )}
      {stage === "qualified" && (
        <Button size="sm" onClick={() => onStageChange("visit_scheduled")} disabled={loading}>
          📅 Agendar Visita
        </Button>
      )}
      {stage === "visit_scheduled" && (
        <>
          <Button
            size="sm"
            variant="outline"
            onClick={() => onStageChange("visiting")}
            disabled={loading}
          >
            🏠 Em visita
          </Button>
        </>
      )}
      {stage === "proposal" && (
        <Button size="sm" onClick={() => onStageChange("negotiating")} disabled={loading}>
          🤝 Iniciar Negociação
        </Button>
      )}
      {stage === "negotiating" && (
        <>
          <Button size="sm" variant="outline" onClick={() => onStageChange("won")} disabled={loading}>
            🏆 Marcar como Ganho
          </Button>
          <Button size="sm" variant="destructive" onClick={() => onStageChange("lost")} disabled={loading}>
            ✗ Marcar como Perdido
          </Button>
        </>
      )}
      {canReassign && (
        <Button size="sm" variant="ghost" onClick={() => setShowReassign((v) => !v)}>
          👤 Reatribuir
        </Button>
      )}
      {showReassign && canReassign && (
        <div className="w-full rounded border bg-white p-2">
          <input
            type="number"
            placeholder="ID do corretor"
            className="mr-2 rounded border px-2 py-1 text-sm"
            id="reassign-owner-id"
          />
          <Button
            size="sm"
            onClick={() => {
              const input = document.getElementById("reassign-owner-id") as HTMLInputElement;
              const id = input?.value ? parseInt(input.value, 10) : 0;
              if (id) onReassign(id);
              setShowReassign(false);
            }}
          >
            Confirmar
          </Button>
        </div>
      )}
    </div>
  );
}
