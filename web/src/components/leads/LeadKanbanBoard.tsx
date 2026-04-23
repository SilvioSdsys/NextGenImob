import {
  DndContext,
  DragOverlay,
  PointerSensor,
  KeyboardSensor,
  useSensor,
  useSensors,
  closestCenter,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { useState, useCallback, useMemo, useRef } from "react";
import type { LeadStage } from "../../types/leads";
import { ALLOWED_TRANSITIONS, STAGE_CONFIG } from "../../types/leads";
import { isStageTransitionAllowed } from "../../lib/leads-utils";
import { useLeadsStore } from "../../store/leads";
import { useLeadMutations, leadToast } from "../../hooks/useLeadMutations";
import { LeadKanbanColumn } from "./LeadKanbanColumn";
import { LeadCard } from "./LeadCard";
import { setLeadToast } from "../../hooks/useLeadMutations";
import type { Lead } from "../../types/leads";

interface LeadKanbanBoardProps {
  onToast?: (msg: string, type?: "success" | "error") => void;
  onLeadMoved?: () => void;
}

// Board do Pipeline (8 colunas). Mantém "visiting" no domínio/tipos,
// mas não exibe como coluna no kanban conforme UX esperada.
const PIPELINE_STAGE_ORDER: LeadStage[] = [
  "new",
  "contacted",
  "qualified",
  "visit_scheduled",
  "proposal",
  "negotiating",
  "won",
  "lost",
];

export function LeadKanbanBoard({ onToast, onLeadMoved }: LeadKanbanBoardProps) {
  const leadsByStage = useLeadsStore((s) => s.leadsByStage);
  const openDrawer = useLeadsStore((s) => s.openDrawer);
  const { updateStage } = useLeadMutations();
  const [activeLead, setActiveLead] = useState<Lead | null>(null);
  const justDraggedRef = useRef(false);
  if (onToast) setLeadToast(onToast);

  const onCardClick = useCallback(
    (leadId: number) => {
      if (!justDraggedRef.current) openDrawer(leadId);
    },
    [openDrawer]
  );

  const allLeads = useMemo(
    () => (Object.values(leadsByStage) as Lead[][]).flat(),
    [leadsByStage]
  );

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 8 } }),
    useSensor(KeyboardSensor)
  );

  const handleDragStart = useCallback((event: DragStartEvent) => {
    justDraggedRef.current = true;
    const data = event.active.data.current as { lead?: Lead };
    if (data?.lead) setActiveLead(data.lead);
  }, []);

  const resolveToStage = useCallback(
    (overId: string | number): LeadStage | undefined => {
      const idStr = String(overId);
      if (PIPELINE_STAGE_ORDER.includes(idStr as LeadStage)) return idStr as LeadStage;
      const match = idStr.match(/^lead-(.+)$/);
      if (match) {
        const leadId = match[1];
        const lead = allLeads.find((l) => String(l.id) === leadId);
        return lead?.stage as LeadStage | undefined;
      }
      return undefined;
    },
    [allLeads]
  );

  const handleDragEnd = useCallback(
    (event: DragEndEvent) => {
      setActiveLead(null);
      setTimeout(() => {
        justDraggedRef.current = false;
      }, 150);
      const { active, over } = event;
      if (!over) return;
      const lead = active.data.current?.lead as Lead | undefined;
      if (!lead) return;
      const fromStage = lead.stage as LeadStage;
      const toStage = resolveToStage(over.id);
      if (!toStage || toStage === fromStage) return;
      if (fromStage === "won" || fromStage === "lost") return;
      if (!isStageTransitionAllowed(fromStage, toStage)) {
        leadToast(
          `Não é possível mover de "${STAGE_CONFIG[fromStage].label}" para "${STAGE_CONFIG[toStage].label}"`,
          "error"
        );
        return;
      }
      if (!ALLOWED_TRANSITIONS[fromStage]?.includes(toStage)) {
        leadToast(
          `Não é possível mover de "${STAGE_CONFIG[fromStage].label}" para "${STAGE_CONFIG[toStage].label}"`,
          "error"
        );
        return;
      }
      updateStage(lead.id, fromStage, toStage)
        .then(() => onLeadMoved?.())
        .catch(() => {});
    },
    [updateStage, onLeadMoved, resolveToStage]
  );

  const handleDragCancel = useCallback(() => {
    setActiveLead(null);
    setTimeout(() => {
      justDraggedRef.current = false;
    }, 150);
  }, []);

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
      onDragCancel={handleDragCancel}
    >
      <div
        className="flex h-full w-full gap-3 overflow-x-auto overflow-y-hidden pb-2 [&::-webkit-scrollbar]:h-1.5 [&::-webkit-scrollbar-track]:bg-transparent [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-gray-300 hover:[&::-webkit-scrollbar-thumb]:bg-gray-400"
      >
        {PIPELINE_STAGE_ORDER.map((stage) => (
          <LeadKanbanColumn
            key={stage}
            stage={stage}
            leads={leadsByStage[stage] ?? []}
            onCardClick={onCardClick}
          />
        ))}
      </div>
      <DragOverlay>
        {activeLead ? (
          <div className="rounded-lg shadow-lg">
            <LeadCard lead={activeLead} isDragging isOverlay />
          </div>
        ) : null}
      </DragOverlay>
    </DndContext>
  );
}
