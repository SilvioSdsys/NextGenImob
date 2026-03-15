import { useState, useEffect } from "react";
import { MessageCircle, Mail, StickyNote, User } from "lucide-react";
import { api } from "../../lib/api";
import { useAuthStore } from "../../store/auth";
import { useLeadsStore } from "../../store/leads";
import { useWebSocket } from "../../hooks/useWebSocket";
import type { Lead, LeadDetail, LeadInteraction } from "../../types/leads";
import { STAGE_CONFIG } from "../../types/leads";
import { formatRelativeTime, truncateBody } from "../../lib/leads-utils";
import { LeadInteractionForm } from "./LeadInteractionForm";
import { Button } from "../ui/Button";

type InboxTab = "whatsapp" | "email" | "note";

const TAB_CONFIG: { id: InboxTab; label: string; icon: React.ReactNode; type: LeadInteraction["type"] }[] = [
  { id: "whatsapp", label: "WhatsApp", icon: <MessageCircle className="h-4 w-4" />, type: "whatsapp" },
  { id: "email", label: "Email", icon: <Mail className="h-4 w-4" />, type: "email" },
  { id: "note", label: "Notas", icon: <StickyNote className="h-4 w-4" />, type: "note" },
];

export function OmnichannelInbox() {
  const user = useAuthStore((s) => s.user);
  const openDrawer = useLeadsStore((s) => s.openDrawer);
  const [tab, setTab] = useState<InboxTab>("whatsapp");
  const [leads, setLeads] = useState<Lead[]>([]);
  const [selectedLead, setSelectedLead] = useState<LeadDetail | null>(null);
  const [unreadByTab, setUnreadByTab] = useState<Record<InboxTab, number>>({ whatsapp: 0, email: 0, note: 0 });
  const [loading, setLoading] = useState(true);

  useWebSocket(user?.user_id ?? 0, {
    onNotification: (msg) => {
      if (msg.type === "whatsapp_message") {
        setUnreadByTab((prev) => ({ ...prev, whatsapp: prev.whatsapp + 1 }));
        if (selectedLead && msg.data?.lead_id === selectedLead.id) {
          fetchLeadDetail(selectedLead.id);
        }
      }
    },
  });

  const fetchLeads = async () => {
    setLoading(true);
    try {
      const res = await api.get<{ items: Lead[]; total: number }>("/leads/", { params: { page_size: 50 } });
      setLeads(res.data.items);
    } catch {
      setLeads([]);
    } finally {
      setLoading(false);
    }
  };

  const fetchLeadDetail = async (leadId: number) => {
    try {
      const res = await api.get<LeadDetail>(`/leads/${leadId}`);
      setSelectedLead(res.data);
    } catch {
      setSelectedLead(null);
    }
  };

  useEffect(() => {
    fetchLeads();
  }, []);

  const currentType = TAB_CONFIG.find((t) => t.id === tab)?.type ?? "note";
  const filteredInteractions = selectedLead?.interactions?.filter((i) => i.type === currentType) ?? [];
  const sortedInteractions = [...filteredInteractions].sort(
    (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
  );

  const handleSelectLead = (lead: Lead) => {
    setSelectedLead(null);
    fetchLeadDetail(lead.id);
    setUnreadByTab((prev) => ({ ...prev, [tab]: 0 }));
  };

  const handleNewNote = async (data: { type: string; body?: string; metadata?: Record<string, unknown> }) => {
    if (!selectedLead) return;
    try {
      await api.post(`/leads/${selectedLead.id}/interactions`, data);
      fetchLeadDetail(selectedLead.id);
    } catch {
      // toast error
    }
  };

  return (
    <div className="flex h-full">
      <div className="flex w-80 flex-col border-r bg-slate-50">
        <div className="flex border-b bg-white">
          {TAB_CONFIG.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`flex flex-1 items-center justify-center gap-1 px-2 py-2 text-sm ${
                tab === t.id ? "border-b-2 border-slate-900 font-medium text-slate-900" : "text-slate-500"
              }`}
              onClick={() => setTab(t.id)}
            >
              {t.icon}
              {t.label}
              {unreadByTab[t.id] > 0 && (
                <span className="rounded-full bg-red-500 px-1.5 py-0.5 text-xs text-white">
                  {unreadByTab[t.id]}
                </span>
              )}
            </button>
          ))}
        </div>
        <div className="flex-1 overflow-y-auto">
          {loading ? (
            <p className="p-4 text-sm text-slate-500">Carregando...</p>
          ) : (
            leads.map((lead) => (
              <button
                key={lead.id}
                type="button"
                className={`w-full border-b px-4 py-3 text-left hover:bg-slate-100 ${
                  selectedLead?.id === lead.id ? "bg-slate-100" : ""
                }`}
                onClick={() => handleSelectLead(lead)}
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-slate-900">{lead.name}</span>
                  <span className="text-xs text-slate-500">{formatRelativeTime(lead.created_at)}</span>
                </div>
                <div className="mt-0.5 text-xs text-slate-500">
                  {STAGE_CONFIG[lead.stage as keyof typeof STAGE_CONFIG]?.label ?? lead.stage}
                </div>
              </button>
            ))
          )}
        </div>
      </div>
      <div className="flex flex-1 flex-col bg-white">
        {selectedLead ? (
          <>
            <header className="flex items-center justify-between border-b px-4 py-3">
              <div>
                <h2 className="font-semibold text-slate-900">{selectedLead.name}</h2>
                <span className="text-sm text-slate-500">
                  {STAGE_CONFIG[selectedLead.stage as keyof typeof STAGE_CONFIG]?.label}
                </span>
              </div>
              <Button size="sm" variant="outline" onClick={() => openDrawer(selectedLead.id)}>
                <User className="mr-1 h-4 w-4" /> Ver Lead Completo
              </Button>
            </header>
            <div className="flex-1 overflow-y-auto p-4">
              {sortedInteractions.length === 0 ? (
                <p className="text-sm text-slate-500">Nenhuma interação deste tipo.</p>
              ) : (
                <ul className="space-y-3">
                  {sortedInteractions.map((i) => (
                    <li
                      key={i.id}
                      className={`rounded-lg border p-3 text-sm ${
                        i.type === "stage_change" ? "border-blue-200 bg-blue-50" : "border-slate-200 bg-slate-50"
                      }`}
                    >
                      <span className="text-slate-500">{formatRelativeTime(i.created_at)}</span>
                      <p className="mt-1 text-slate-900">{i.body ?? truncateBody(i.transcription_text, 200)}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <footer className="border-t p-4">
              <LeadInteractionForm
                leadId={selectedLead.id}
                onSubmit={handleNewNote}
                loading={false}
              />
            </footer>
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center text-slate-500">
            Selecione um lead para ver a conversa.
          </div>
        )}
      </div>
    </div>
  );
}
