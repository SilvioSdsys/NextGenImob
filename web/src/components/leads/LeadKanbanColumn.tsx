import { useDroppable } from "@dnd-kit/core";
import type { Lead, LeadStage } from "../../types/leads";
import { STAGE_CONFIG } from "../../types/leads";
import { formatVGV } from "../../lib/leads-utils";
import { LeadCard } from "./LeadCard";

interface LeadKanbanColumnProps {
  stage: LeadStage;
  leads: Lead[];
  vgv?: number;
  onCardClick?: (leadId: number) => void;
}

export function LeadKanbanColumn({ stage, leads, vgv, onCardClick }: LeadKanbanColumnProps) {
  const { isOver, setNodeRef } = useDroppable({ id: stage });
  const config = STAGE_CONFIG[stage] ?? STAGE_CONFIG.new;

  return (
    <div
      ref={setNodeRef}
      className={`flex min-w-[280px] max-w-[320px] flex-shrink-0 flex-col rounded-lg border ${config.color} ${
        isOver ? "ring-2 ring-dashed ring-slate-400" : ""
      }`}
    >
      <div className={`flex items-center justify-between gap-2 rounded-t-lg px-3 py-2 ${config.textColor}`}>
        <div className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${config.badgeColor}`} />
          <span className="font-semibold">{config.label}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className={`rounded px-2 py-0.5 text-sm font-medium ${config.badgeColor}`}>
            {leads.length}
          </span>
          {vgv != null && vgv > 0 && (
            <span className="text-xs">VGV: {formatVGV(vgv)}</span>
          )}
        </div>
      </div>
      <div className="max-h-[calc(100vh-200px)] flex-1 space-y-2 overflow-y-auto p-2">
        {leads.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center text-sm text-slate-500">
            <p>Nenhum lead aqui</p>
          </div>
        ) : (
          leads.map((lead) => (
            <LeadCard key={lead.id} lead={lead} onCardClick={onCardClick} />
          ))
        )}
      </div>
    </div>
  );
}
