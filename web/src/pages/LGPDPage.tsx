/**
 * Painel LGPD — solicitações e ferramentas de anonimização.
 * Rota: /settings/lgpd · billing:manage
 */
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

type LGPDRequestRow = {
  id: number;
  tenant_id: number;
  request_type: string;
  status: string;
  requester_email: string | null;
  created_at: string | null;
};

function daysSince(iso: string | null): number {
  if (!iso) return 0;
  const d = new Date(iso).getTime();
  return Math.floor((Date.now() - d) / (86400 * 1000));
}

export default function LGPDPage() {
  const qc = useQueryClient();
  const [leadId, setLeadId] = useState("");
  const [reportJson, setReportJson] = useState<string | null>(null);
  const [confirmText, setConfirmText] = useState("");
  const [showAnonModal, setShowAnonModal] = useState(false);

  const pendingQ = useQuery({
    queryKey: ["lgpd", "requests", "pending"],
    queryFn: () =>
      api.get<LGPDRequestRow[]>("/lgpd/requests?status=pending").then((r) => r.data),
  });

  const patchM = useMutation({
    mutationFn: (p: { id: number; status: string; rejection_reason?: string }) =>
      api.patch(`/lgpd/requests/${p.id}`, {
        status: p.status,
        rejection_reason: p.rejection_reason ?? null,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["lgpd", "requests"] }),
  });

  const rows = pendingQ.data ?? [];

  const sorted = useMemo(
    () => [...rows].sort((a, b) => (b.created_at ?? "").localeCompare(a.created_at ?? "")),
    [rows],
  );

  async function downloadReport() {
    const id = Number(leadId);
    if (!Number.isFinite(id) || id <= 0) {
      alert("Informe um ID de lead válido.");
      return;
    }
    try {
      const r = await api.get<Record<string, unknown>>(`/lgpd/leads/${id}/report`);
      const text = JSON.stringify(r.data, null, 2);
      setReportJson(text);
      const blob = new Blob([text], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `lgpd-report-lead-${id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      alert("Não foi possível gerar o relatório (lead inexistente ou sem permissão).");
    }
  }

  async function runAnonymize() {
    const id = Number(leadId);
    if (!Number.isFinite(id) || id <= 0) {
      alert("Informe um ID de lead válido.");
      return;
    }
    if (confirmText !== "CONFIRMAR") {
      alert('Digite exatamente CONFIRMAR para prosseguir.');
      return;
    }
    try {
      await api.delete(`/lgpd/leads/${id}/personal-data`);
      alert("Dados anonimizados com sucesso.");
      setShowAnonModal(false);
      setConfirmText("");
    } catch (e: unknown) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Falha na anonimização.";
      alert(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
  }

  return (
    <div style={{ padding: 24, maxWidth: 960 }}>
      <h1 style={{ fontSize: 22, marginBottom: 8 }}>Privacidade (LGPD)</h1>
      <p style={{ color: "#64748b", marginBottom: 28, fontSize: 14 }}>
        Solicitações de titulares e ferramentas para relatório de acesso e exclusão (Art. 18).
      </p>

      <section style={{ marginBottom: 40 }}>
        <h2 style={{ fontSize: 17, marginBottom: 12 }}>Solicitações pendentes</h2>
        {pendingQ.isLoading && <p>Carregando…</p>}
        {sorted.length === 0 && !pendingQ.isLoading && (
          <p style={{ color: "#64748b" }}>Nenhuma solicitação pendente.</p>
        )}
        {sorted.length > 0 && (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ textAlign: "left", borderBottom: "1px solid #e2e8f0" }}>
                  <th style={{ padding: 8 }}>Protocolo</th>
                  <th style={{ padding: 8 }}>Tipo</th>
                  <th style={{ padding: 8 }}>E-mail</th>
                  <th style={{ padding: 8 }}>Data</th>
                  <th style={{ padding: 8 }}>Dias</th>
                  <th style={{ padding: 8 }} />
                </tr>
              </thead>
              <tbody>
                {sorted.map((row) => {
                  const d = daysSince(row.created_at);
                  return (
                    <tr key={row.id} style={{ borderBottom: "1px solid #f1f5f9" }}>
                      <td style={{ padding: 8 }}>{row.id}</td>
                      <td style={{ padding: 8 }}>{row.request_type}</td>
                      <td style={{ padding: 8 }}>{row.requester_email ?? "—"}</td>
                      <td style={{ padding: 8 }}>
                        {row.created_at ? new Date(row.created_at).toLocaleString("pt-BR") : "—"}
                      </td>
                      <td style={{ padding: 8 }}>
                        {d > 10 ? (
                          <span
                            style={{
                              background: "#fee2e2",
                              color: "#b91c1c",
                              padding: "2px 8px",
                              borderRadius: 6,
                              fontSize: 12,
                              fontWeight: 600,
                            }}
                          >
                            {d}d
                          </span>
                        ) : (
                          `${d}d`
                        )}
                      </td>
                      <td style={{ padding: 8, display: "flex", gap: 8, flexWrap: "wrap" }}>
                        <button
                          type="button"
                          style={{ fontSize: 12, padding: "4px 10px" }}
                          onClick={() => patchM.mutate({ id: row.id, status: "completed" })}
                        >
                          Concluir
                        </button>
                        <button
                          type="button"
                          style={{ fontSize: 12, padding: "4px 10px" }}
                          onClick={() => {
                            const reason = window.prompt("Motivo da rejeição?");
                            if (reason)
                              patchM.mutate({
                                id: row.id,
                                status: "rejected",
                                rejection_reason: reason,
                              });
                          }}
                        >
                          Rejeitar
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2 style={{ fontSize: 17, marginBottom: 12 }}>Ferramentas por lead</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-end", marginBottom: 16 }}>
          <div>
            <label style={{ fontSize: 12, display: "block", marginBottom: 4 }}>ID do lead</label>
            <input
              value={leadId}
              onChange={(e) => setLeadId(e.target.value)}
              placeholder="ex: 12345"
              style={{ padding: 8, width: 160 }}
            />
          </div>
          <button
            type="button"
            onClick={downloadReport}
            style={{
              padding: "8px 14px",
              background: "#2563eb",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              fontWeight: 600,
            }}
          >
            Gerar relatório (JSON)
          </button>
          <button
            type="button"
            onClick={() => setShowAnonModal(true)}
            style={{
              padding: "8px 14px",
              background: "#b91c1c",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              fontWeight: 600,
            }}
          >
            Anonimizar dados
          </button>
        </div>
        {reportJson && (
          <pre
            style={{
              maxHeight: 240,
              overflow: "auto",
              fontSize: 11,
              background: "#f8fafc",
              padding: 12,
              borderRadius: 8,
              border: "1px solid #e2e8f0",
            }}
          >
            {reportJson.slice(0, 4000)}
            {reportJson.length > 4000 ? "\n…" : ""}
          </pre>
        )}
      </section>

      {showAnonModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15,23,42,0.45)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 50,
            padding: 16,
          }}
        >
          <div
            style={{
              background: "#fff",
              borderRadius: 12,
              padding: 24,
              maxWidth: 440,
              boxShadow: "0 20px 50px rgba(0,0,0,0.15)",
            }}
          >
            <h3 style={{ marginTop: 0 }}>Confirmar anonimização</h3>
            <p style={{ fontSize: 14, color: "#334155" }}>
              Esta ação é <strong>IRREVERSÍVEL</strong>. Os dados pessoais do lead serão substituídos por
              &quot;[DADO REMOVIDO — LGPD]&quot;. Dados estatísticos (estágio, origem, score, datas) serão
              mantidos. Leads com contrato assinado não podem ser anonimizados (retenção legal 10 anos).
            </p>
            <p style={{ fontSize: 13, fontWeight: 600 }}>Digite CONFIRMAR para prosseguir:</p>
            <input
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              style={{ width: "100%", padding: 8, marginBottom: 16 }}
              autoFocus
            />
            <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
              <button type="button" onClick={() => setShowAnonModal(false)}>
                Cancelar
              </button>
              <button
                type="button"
                style={{ background: "#b91c1c", color: "#fff", padding: "8px 14px", border: "none", borderRadius: 8 }}
                onClick={runAnonymize}
              >
                Anonimizar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
