import { useLeadsStore } from "../../store/leads";
import { OmnichannelInbox } from "../../components/leads/OmnichannelInbox";
import { LeadDetailDrawer } from "../../components/leads/LeadDetailDrawer";

export default function InboxPage() {
  const selectedLeadId = useLeadsStore((s) => s.selectedLeadId);
  const isDrawerOpen = useLeadsStore((s) => s.isDrawerOpen);
  const closeDrawer = useLeadsStore((s) => s.closeDrawer);

  return (
    <div className="flex h-full flex-col">
      <header className="border-b bg-white px-4 py-3">
        <h1 className="text-xl font-semibold text-slate-900">Caixa de entrada</h1>
      </header>
      <div className="flex-1 overflow-hidden">
        <OmnichannelInbox />
      </div>
      <LeadDetailDrawer
        leadId={selectedLeadId}
        open={isDrawerOpen}
        onClose={closeDrawer}
      />
    </div>
  );
}
