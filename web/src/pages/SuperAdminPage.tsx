import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useRole } from "@/hooks/usePermission";
import type { GlobalMetrics, SuperAdminTenant } from "@/types/billing";
import { MRRMetricsPanel } from "@/components/admin/MRRMetricsPanel";
import { TenantTable } from "@/components/admin/TenantTable";
import { TenantOverrideModal } from "@/components/admin/TenantOverrideModal";

export function SuperAdminPage() {
  const isSuperAdmin = useRole("super_admin");
  const [overrideTenantId, setOverrideTenantId] = useState<number | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");

  const { data: metrics, isLoading: mLoading, isError: mErr } = useQuery({
    queryKey: ["admin", "metrics"],
    queryFn: () => api.get<GlobalMetrics>("/admin/metrics").then((r) => r.data),
    enabled: isSuperAdmin,
    staleTime: 60_000,
    refetchInterval: 120_000,
    retry: false,
  });

  const { data: tenants = [], isLoading: tLoading, isError: tErr } = useQuery({
    queryKey: ["admin", "tenants", statusFilter, search],
    queryFn: () =>
      api
        .get<SuperAdminTenant[]>("/admin/tenants", {
          params: {
            ...(statusFilter ? { status_filter: statusFilter } : {}),
            ...(search.trim() ? { search: search.trim() } : {}),
          },
        })
        .then((r) => r.data),
    enabled: isSuperAdmin,
    staleTime: 30_000,
    retry: false,
  });

  if (!isSuperAdmin) {
    return <p className="text-sm text-slate-600">Acesso restrito a super administradores.</p>;
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6 p-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Super Admin</h1>
        <span className="text-sm text-slate-500">NextGen Imob SaaS</span>
      </div>

      {mLoading && <p className="text-sm text-slate-500">Carregando métricas…</p>}
      {mErr && <p className="text-sm text-red-500">Não foi possível carregar /admin/metrics.</p>}
      {metrics && <MRRMetricsPanel metrics={metrics} />}

      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          type="search"
          placeholder="Buscar tenant…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 rounded-md border border-slate-200 px-3 py-2 text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="w-full rounded-md border border-slate-200 px-3 py-2 text-sm sm:w-52"
        >
          <option value="">Todos os status</option>
          <option value="active">Ativos</option>
          <option value="past_due">Em atraso</option>
          <option value="grace_period">Grace period</option>
          <option value="suspended">Suspensos</option>
          <option value="cancelled">Cancelados</option>
        </select>
      </div>

      {tLoading && <p className="text-sm text-slate-500">Carregando tenants…</p>}
      {tErr && <p className="text-sm text-red-500">Não foi possível carregar /admin/tenants.</p>}
      {!tLoading && !tErr && (
        <TenantTable
          tenants={tenants}
          onOverride={(id) => {
            setOverrideTenantId(id);
            setModalOpen(true);
          }}
        />
      )}

      <TenantOverrideModal
        tenantId={overrideTenantId}
        open={modalOpen}
        onOpenChange={(open) => {
          setModalOpen(open);
          if (!open) setOverrideTenantId(null);
        }}
      />
    </div>
  );
}
