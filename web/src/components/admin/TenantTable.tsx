import type { SuperAdminTenant } from "@/types/billing";
import { Button } from "@/components/ui/Button";

interface TenantTableProps {
  tenants: SuperAdminTenant[];
  onOverride: (tenantId: number) => void;
}

export function TenantTable({ tenants, onOverride }: TenantTableProps) {
  if (tenants.length === 0) {
    return (
      <p style={{ fontSize: "14px", color: "var(--sidebar-text)" }}>Nenhum tenant encontrado.</p>
    );
  }

  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px" }}>
        <thead>
          <tr style={{ textAlign: "left", borderBottom: "1px solid var(--sidebar-border)" }}>
            <th style={{ padding: "10px 8px" }}>Nome</th>
            <th style={{ padding: "10px 8px" }}>Status</th>
            <th style={{ padding: "10px 8px" }}>Plano</th>
            <th style={{ padding: "10px 8px" }}>Leads</th>
            <th style={{ padding: "10px 8px" }}>Fim período</th>
            <th style={{ padding: "10px 8px" }} />
          </tr>
        </thead>
        <tbody>
          {tenants.map((t) => (
            <tr key={t.id} style={{ borderBottom: "1px solid var(--sidebar-border)" }}>
              <td style={{ padding: "10px 8px" }}>{t.name}</td>
              <td style={{ padding: "10px 8px" }}>{t.status}</td>
              <td style={{ padding: "10px 8px" }}>{t.plan_name}</td>
              <td style={{ padding: "10px 8px" }}>
                {t.leads_used_current_month} / {t.max_leads_per_month < 0 ? "∞" : t.max_leads_per_month}
              </td>
              <td style={{ padding: "10px 8px" }}>{new Date(t.current_period_end).toLocaleDateString("pt-BR")}</td>
              <td style={{ padding: "10px 8px" }}>
                <Button type="button" size="sm" variant="outline" onClick={() => onOverride(t.id)}>
                  Override
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
