import { Button } from "../../components/ui/Button";
import { LeadFilters } from "../../components/leads/LeadFilters";
import { LeadKanbanBoard } from "../../components/leads/LeadKanbanBoard";
import { LeadDetailDrawer } from "../../components/leads/LeadDetailDrawer";
import { useLeads } from "@/hooks/useLeads";
import { useLeadFilters } from "../../hooks/useLeadFilters";
import { useLeadsStore } from "../../store/leads";

/** Altura útil: viewport − topbar (64px) − padding vertical do main (32px × 2). */
const PIPELINE_PAGE_HEIGHT = "calc(100vh - 128px)";

export default function LeadsPage() {
  const { filters, setFilter, resetFilters, hasActiveFilters, page, pageSize } = useLeadFilters();
  const { data, isLoading, error, refetch } = useLeads(filters, page, pageSize);

  const selectedLeadId = useLeadsStore((s) => s.selectedLeadId);
  const isDrawerOpen = useLeadsStore((s) => s.isDrawerOpen);
  const closeDrawer = useLeadsStore((s) => s.closeDrawer);

  return (
    <div
      className="flex flex-col overflow-hidden"
      style={{ height: PIPELINE_PAGE_HEIGHT, maxHeight: PIPELINE_PAGE_HEIGHT }}
    >
      <div className="flex flex-shrink-0 flex-wrap items-center justify-between gap-2 border-b border-gray-100 pb-4">
        <h1 className="text-2xl font-bold">Funil</h1>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          Recarregar
        </Button>
      </div>

      <div className="flex-shrink-0 pt-4">
        <LeadFilters
          filters={filters}
          setFilter={setFilter}
          resetFilters={resetFilters}
          hasActiveFilters={hasActiveFilters}
          total={data?.total ?? 0}
          page={page}
          pageSize={pageSize}
        />
      </div>

      {error && (
        <div className="mb-4 flex-shrink-0 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error.message}
        </div>
      )}

      <div className="min-h-0 flex-1 overflow-hidden pt-2">
        {isLoading && <p className="text-sm text-gray-600">Carregando leads...</p>}
        {!isLoading && (
          <div className="h-full min-h-0">
            <LeadKanbanBoard onLeadMoved={refetch} />
          </div>
        )}
      </div>

      <LeadDetailDrawer
        leadId={selectedLeadId}
        open={isDrawerOpen && selectedLeadId != null}
        onClose={closeDrawer}
        refetchLeads={refetch}
      />
    </div>
  );
}
