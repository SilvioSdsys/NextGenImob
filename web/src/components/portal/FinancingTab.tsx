/**
 * Aba Financiamento no portal do cliente (dados já carregados).
 */
import type {
  FinancingDetailResponse,
  FinancingDocumentDto,
  FinancingUploadLink,
} from "@/types/financing";

const STATUS_STEPS: { key: string; label: string; icon: string }[] = [
  { key: "documentacao", label: "Documentação", icon: "📄" },
  { key: "analise_banco", label: "Análise Bancária", icon: "🏦" },
  { key: "aprovado", label: "Aprovado", icon: "✓" },
  { key: "contrato_banco", label: "Contrato Bancário", icon: "✍️" },
  { key: "liberado", label: "Crédito Liberado", icon: "🎉" },
];

function stepIndex(status: string): number {
  if (status === "liberado") return STATUS_STEPS.length;
  if (status === "contrato_banco") return 3;
  if (status === "aprovado" || status === "aprovado_parcial") return 2;
  if (status === "analise_banco" || status === "complementacao") return 1;
  return 0;
}

function docStatusLabel(s: string) {
  const m: Record<string, string> = {
    pending: "Pendente",
    uploaded: "Enviado",
    validated: "Validado",
    rejected: "Rejeitado",
  };
  return m[s] ?? s;
}

function linkByDocId(links: FinancingUploadLink[] | null | undefined): Map<number, string> {
  const m = new Map<number, string>();
  (links ?? []).forEach((l) => {
    m.set(l.doc_id, l.upload_url);
  });
  return m;
}

export function FinancingTab({ data }: { data: FinancingDetailResponse }) {
  const { process, documents, timeline } = data;
  const idx = stepIndex(process.status);
  const uploadByDoc = linkByDocId(data.upload_links ?? undefined);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "24px", maxWidth: 720 }}>
      <section>
        <h2 style={{ fontSize: "18px", marginBottom: "12px" }}>Andamento</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", alignItems: "center" }}>
          {STATUS_STEPS.map((s, i) => (
            <div
              key={s.key}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                padding: "8px 12px",
                borderRadius: 8,
                background: i <= idx ? "rgba(59,130,246,0.15)" : "rgba(148,163,184,0.12)",
                color: i <= idx ? "#1d4ed8" : "#64748b",
                fontSize: 13,
                fontWeight: i === idx ? 600 : 500,
              }}
            >
              <span>{s.icon}</span>
              {s.label}
            </div>
          ))}
        </div>
        <p style={{ marginTop: 10, fontSize: 13, color: "#64748b" }}>
          Status atual: <strong>{process.status}</strong>
        </p>
      </section>

      <section>
        <h2 style={{ fontSize: "18px", marginBottom: "12px" }}>Documentos</h2>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: 10 }}>
          {documents.map((d: FinancingDocumentDto) => {
            const uploadUrl = uploadByDoc.get(d.id);
            const showLink = (d.status === "pending" || d.status === "rejected") && uploadUrl;
            return (
              <li
                key={d.id}
                style={{
                  border: "1px solid #e2e8f0",
                  borderRadius: 10,
                  padding: 12,
                  background: "#fff",
                }}
              >
                <div style={{ fontWeight: 600 }}>{d.label}</div>
                <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                  {docStatusLabel(d.status)}
                  {d.rejection_reason ? ` — ${d.rejection_reason}` : ""}
                </div>
                {showLink && (
                  <a
                    href={uploadUrl}
                    style={{ fontSize: 13, marginTop: 8, display: "inline-block", color: "#2563eb" }}
                  >
                    {d.status === "rejected" ? "Reenviar documento" : "Enviar documento"}
                  </a>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      {process.fgts_balance != null && (
        <section
          style={{
            padding: 16,
            borderRadius: 12,
            background: "linear-gradient(135deg, #ecfdf5, #d1fae5)",
            border: "1px solid #6ee7b7",
          }}
        >
          <h3 style={{ margin: 0, fontSize: 15 }}>Saldo FGTS (consulta)</h3>
          <p style={{ margin: "8px 0 0", fontSize: 22, fontWeight: 700 }}>
            R$ {Number(process.fgts_balance).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}
          </p>
        </section>
      )}

      {(process.status === "aprovado" || process.status === "aprovado_parcial") &&
        (process.approved_value || process.interest_rate || process.term_months) && (
          <section style={{ padding: 16, borderRadius: 12, border: "1px solid #cbd5e1" }}>
            <h3 style={{ margin: 0, fontSize: 15 }}>Condições aprovadas</h3>
            {process.approved_value != null && (
              <p style={{ margin: "8px 0 0" }}>
                Valor: R${" "}
                {Number(process.approved_value).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}
              </p>
            )}
            {process.interest_rate != null && (
              <p style={{ margin: 4 }}>Taxa: {(Number(process.interest_rate) * 100).toFixed(2)}% a.a.</p>
            )}
            {process.term_months != null && <p style={{ margin: 4 }}>Prazo: {process.term_months} meses</p>}
          </section>
        )}

      <section>
        <h2 style={{ fontSize: "18px", marginBottom: "12px" }}>Histórico</h2>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "flex", flexDirection: "column", gap: 8 }}>
          {timeline.map((t) => (
            <li
              key={t.id}
              style={{
                fontSize: 13,
                padding: "8px 0",
                borderBottom: "1px solid #e2e8f0",
                color: "#334155",
              }}
            >
              <span style={{ color: "#94a3b8", fontSize: 12 }}>
                {t.created_at ? new Date(t.created_at).toLocaleString("pt-BR") : ""}
              </span>
              <br />
              {t.description}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
