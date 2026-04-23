import { useDroppable } from "@dnd-kit/core";
import type { Lead, LeadStage } from "../../types/leads";
import { STAGE_CONFIG } from "../../types/leads";
import { LeadCard } from "./LeadCard";

interface LeadKanbanColumnProps {
  stage: LeadStage;
  leads: Lead[];
  onCardClick?: (leadId: number) => void;
}

export function LeadKanbanColumn({ stage, leads, onCardClick }: LeadKanbanColumnProps) {
  const { isOver, setNodeRef } = useDroppable({ id: stage });
  const config = STAGE_CONFIG[stage] ?? STAGE_CONFIG.new;

  return (
    <div
      ref={setNodeRef}
      className={`flex min-h-0 min-w-[180px] max-w-[280px] flex-1 flex-col rounded-xl border border-slate-200 p-2 ${config.color} ${
        isOver ? "ring-2 ring-dashed ring-slate-400" : ""
      }`}
    >
      <div className="mb-2 flex flex-shrink-0 items-center justify-between gap-1 px-1">
        <span className="min-w-0 truncate text-xs font-semibold uppercase tracking-wide text-gray-600">
          {config.label}
        </span>
        <span className="ml-1 flex-shrink-0 rounded-full border border-gray-200 bg-white px-2 py-0.5 text-xs text-gray-500">
          {leads.length}
        </span>
      </div>

      <div
        className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto overflow-x-hidden [&::-webkit-scrollbar]:w-1 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-gray-200"
      >
        {leads.length === 0 ? (
          <div className="select-none py-6 text-center text-xs text-gray-400">Nenhum lead aqui</div>
        ) : (
          leads.map((lead) => <LeadCard key={lead.id} lead={lead} onCardClick={onCardClick} />)
        )}
      </div>
    </div>
  );
}
