import { create } from "zustand";
import type { Lead, LeadStage } from "../types/leads";
import { STAGE_ORDER } from "../types/leads";

function groupLeadsByStage(leads: Lead[]): Record<LeadStage, Lead[]> {
  const map = {} as Record<LeadStage, Lead[]>;
  for (const stage of STAGE_ORDER) {
    map[stage] = [];
  }
  for (const lead of leads) {
    const stage = lead.stage as LeadStage;
    if (map[stage]) map[stage].push(lead);
  }
  return map;
}

interface LeadsStore {
  leadsByStage: Record<LeadStage, Lead[]>;
  selectedLeadId: number | null;
  isDrawerOpen: boolean;
  setLeads: (leads: Lead[]) => void;
  moveLeadOptimistic: (leadId: number, fromStage: LeadStage, toStage: LeadStage) => void;
  rollbackMove: (leadId: number, fromStage: LeadStage, toStage: LeadStage) => void;
  openDrawer: (leadId: number) => void;
  closeDrawer: () => void;
  updateLeadInStore: (lead: Lead) => void;
  addLeadToStore: (lead: Lead) => void;
  removeLeadFromStore: (leadId: number) => void;
}

export const useLeadsStore = create<LeadsStore>((set, get) => ({
  leadsByStage: groupLeadsByStage([]),
  selectedLeadId: null,
  isDrawerOpen: false,

  setLeads: (leads) => set({ leadsByStage: groupLeadsByStage(leads) }),

  moveLeadOptimistic: (leadId, fromStage, toStage) => {
    const { leadsByStage } = get();
    const fromList = leadsByStage[fromStage].filter((l) => l.id !== leadId);
    const lead = leadsByStage[fromStage].find((l) => l.id === leadId);
    if (!lead) return;
    const updated = { ...lead, stage: toStage };
    const toList = [...leadsByStage[toStage], updated];
    set({
      leadsByStage: {
        ...leadsByStage,
        [fromStage]: fromList,
        [toStage]: toList,
      },
    });
  },

  rollbackMove: (leadId, fromStage, toStage) => {
    const { leadsByStage } = get();
    const toList = leadsByStage[toStage].filter((l) => l.id !== leadId);
    const lead = leadsByStage[toStage].find((l) => l.id === leadId);
    if (!lead) return;
    const reverted = { ...lead, stage: fromStage };
    const fromList = [...leadsByStage[fromStage], reverted];
    set({
      leadsByStage: {
        ...leadsByStage,
        [fromStage]: fromList,
        [toStage]: toList,
      },
    });
  },

  openDrawer: (leadId) => set({ selectedLeadId: leadId, isDrawerOpen: true }),
  closeDrawer: () => set({ selectedLeadId: null, isDrawerOpen: false }),

  updateLeadInStore: (lead) => {
    const { leadsByStage } = get();
    const stage = lead.stage as LeadStage;
    const next = { ...leadsByStage };
    for (const s of STAGE_ORDER) {
      next[s] = next[s].filter((l) => l.id !== lead.id);
    }
    next[stage].push(lead);
    set({ leadsByStage: next });
  },

  addLeadToStore: (lead) => {
    const { leadsByStage } = get();
    const stage = lead.stage as LeadStage;
    set({
      leadsByStage: {
        ...leadsByStage,
        [stage]: [...leadsByStage[stage], lead],
      },
    });
  },

  removeLeadFromStore: (leadId) => {
    const { leadsByStage } = get();
    const next = { ...leadsByStage };
    for (const s of STAGE_ORDER) {
      next[s] = next[s].filter((l) => l.id !== leadId);
    }
    set({ leadsByStage: next, selectedLeadId: get().selectedLeadId === leadId ? null : get().selectedLeadId, isDrawerOpen: get().selectedLeadId === leadId ? false : get().isDrawerOpen });
  },
}));
