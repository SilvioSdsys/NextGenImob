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
import { STAGE_ORDER, ALLOWED_TRANSITIONS, STAGE_CONFIG } from "../../types/leads";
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
      if (STAGE_ORDER.includes(idStr as LeadStage)) return idStr as LeadStage;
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
        const fromLabel = STAGE_CONFIG[fromStage]?.label ?? fromStage;
        const toLabel = STAGE_CONFIG[toStage]?.label ?? toStage;
        leadToast(`Não é possível mover de "${fromLabel}" para "${toLabel}"`, "error");
        return;
      }
      if (!ALLOWED_TRANSITIONS[fromStage]?.includes(toStage)) {
        const fromLabel = STAGE_CONFIG[fromStage]?.label ?? fromStage;
        const toLabel = STAGE_CONFIG[toStage]?.label ?? toStage;
        leadToast(`Não é possível mover de "${fromLabel}" para "${toLabel}"`, "error");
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
      <div className="flex gap-3 overflow-x-auto pb-2" style={{ minWidth: "max-content" }}>
        {STAGE_ORDER.map((stage) => (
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
