import { create } from "zustand";
import type { RouletteAssignment } from "../types/leads";

interface RouletteState {
  pendingAssignment: RouletteAssignment | null;
  whatsappLinkAfterAccept: string | null;
  setPendingAssignment: (a: RouletteAssignment | null) => void;
  setWhatsAppLink: (url: string | null) => void;
  clear: () => void;
}

export const useRouletteStore = create<RouletteState>((set) => ({
  pendingAssignment: null,
  whatsappLinkAfterAccept: null,
  setPendingAssignment: (pendingAssignment) => set({ pendingAssignment }),
  setWhatsAppLink: (whatsappLinkAfterAccept) => set({ whatsappLinkAfterAccept }),
  clear: () => set({ pendingAssignment: null, whatsappLinkAfterAccept: null }),
}));
