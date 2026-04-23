/**
 * Dashboard de financiamento — KPIs e fila de atenção.
 * Rota: /pos-venda/financiamento · analytics:read
 */
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { FinancingAttentionRow, FinancingSummaryResponse } from "@/types/financing";

export default function FinancingDashboardPage() {
  const summaryQ = useQuery({
    queryKey: ["financing", "summary"],
    queryFn: () => api.get<FinancingSummaryResponse>("/financing/summary").then((r) => r.data),
  });

  const attentionQ = useQuery({
    queryKey: ["financing", "attention"],
    queryFn: () => api.get<FinancingAttentionRow[]>("/financing/attention-queue").then((r) => r.data),
  });

  const byStatusEntries = useMemo(() => {
    const b = summaryQ.data?.by_status ?? {};
    return Object.entries(b).sort((a, c) => c[1] - a[1]);
  }, [summaryQ.data]);

  const maxBar = useMemo(() => Math.max(1, ...byStatusEntries.map(([, n]) => n)), [byStatusEntries]);

  return (
    <div style={{ padding: 24, maxWidth: 960 }}>
      <h1 style={{ fontSize: 22, marginBottom: 8 }}>Pós-venda — Financiamento</h1>
      <p style={{ color: "#64748b", marginBottom: 24 }}>
        Visão consolidada dos processos bancários (modo mock até parceria Caixa/CEF).
      </p>

      {summaryQ.isLoading && <p>Carregando KPIs…</p>}
      {summaryQ.data && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
            gap: 12,
            marginBottom: 28,
          }}
        >
          {[
            { label: "Total", v: summaryQ.data.total },
            { label: "Taxa aprovação", v: `${summaryQ.data.approval_rate}%` },
            { label: "Créditos liberados", v: `${summaryQ.data.release_rate}%` },
            { label: "Em documentação", v: summaryQ.data.pending_docs },
            { label: "Em análise banco", v: summaryQ.data.under_analysis },
          ].map((c) => (
            <div
              key={c.label}
              style={{
                padding: 16,
                borderRadius: 12,
                background: "#fff",
                border: "1px solid #e2e8f0",
              }}
            >
              <div style={{ fontSize: 12, color: "#64748b" }}>{c.label}</div>
              <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{c.v}</div>
            </div>
          ))}
        </div>
      )}

      <section style={{ marginBottom: 32 }}>
        <h2 style={{ fontSize: 16, marginBottom: 12 }}>Pipeline por status</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {byStatusEntries.map(([st, n]) => (
            <div key={st} style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <span style={{ width: 140, fontSize: 12, flexShrink: 0 }}>{st}</span>
              <div
                style={{
                  flex: 1,
                  height: 22,
                  background: "#e2e8f0",
                  borderRadius: 6,
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${(n / maxBar) * 100}%`,
                    height: "100%",
                    background: "#3b82f6",
                    transition: "width 0.3s ease",
                  }}
                />
              </div>
              <span style={{ width: 32, textAlign: "right", fontSize: 13 }}>{n}</span>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 style={{ fontSize: 16, marginBottom: 12 }}>
          Precisam de atenção (&gt; 7 dias em análise ou complementação)
        </h2>
        {attentionQ.isLoading && <p>Carregando…</p>}
        {attentionQ.data && attentionQ.data.length === 0 && (
          <p style={{ color: "#64748b", fontSize: 14 }}>Nenhum processo na fila.</p>
        )}
        {attentionQ.data && attentionQ.data.length > 0 && (
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid #e2e8f0" }}>
                <th style={{ padding: 8 }}>Cliente</th>
                <th style={{ padding: 8 }}>Status</th>
                <th style={{ padding: 8 }}>Última atualização</th>
                <th style={{ padding: 8 }} />
              </tr>
            </thead>
            <tbody>
              {attentionQ.data.map((row) => (
                <tr key={row.process_id} style={{ borderBottom: "1px solid #f1f5f9" }}>
                  <td style={{ padding: 8 }}>{row.lead_name}</td>
                  <td style={{ padding: 8 }}>{row.status}</td>
                  <td style={{ padding: 8 }}>
                    {row.updated_at ? new Date(row.updated_at).toLocaleString("pt-BR") : "—"}
                  </td>
                  <td style={{ padding: 8 }}>
                    <Link to={`/pos-venda/clientes/${row.customer_id}`} style={{ color: "#2563eb" }}>
                      Abrir
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
