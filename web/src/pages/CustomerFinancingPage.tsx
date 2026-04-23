/**
 * Detalhe do cliente — aba Financiamento (admin/gerente).
 * Rota: /pos-venda/clientes/:customerId
 */
import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import axios from "axios";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type {
  FinancingDetailResponse,
  FinancingProcessDto,
  FinancingUploadLink,
} from "@/types/financing";
import { usePermission } from "@/hooks/usePermission";

const STATUSES = [
  "nao_iniciado",
  "documentacao",
  "analise_banco",
  "complementacao",
  "aprovado",
  "aprovado_parcial",
  "reprovado",
  "contrato_banco",
  "liberado",
  "cancelado",
];

const MODALITIES = ["fgts_poupanca", "fgts_direto", "carta_credito", "direto_caixa", "outros"];

export default function CustomerFinancingPage() {
  const { customerId } = useParams<{ customerId: string }>();
  const cid = Number(customerId);
  const qc = useQueryClient();
  const canManage = usePermission("customers:portal_manage");

  const [modality, setModality] = useState("fgts_poupanca");
  const [statusEdit, setStatusEdit] = useState("documentacao");
  const [notes, setNotes] = useState("");
  const [cpfFgts, setCpfFgts] = useState("");

  const detailQ = useQuery({
    queryKey: ["financing", "customer", cid],
    queryFn: () => api.get<FinancingDetailResponse>(`/financing/customers/${cid}`).then((r) => r.data),
    enabled: Number.isFinite(cid) && cid > 0,
    retry: false,
  });

  const startM = useMutation({
    mutationFn: () => api.post<FinancingProcessDto>(`/financing/customers/${cid}/start`, { modality }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["financing", "customer", cid] }),
  });

  const statusM = useMutation({
    mutationFn: () =>
      api.patch<FinancingProcessDto>(`/financing/${detailQ.data?.process.id}/status`, {
        status: statusEdit,
        notes: notes || null,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["financing", "customer", cid] });
      setNotes("");
    },
  });

  const fgtsM = useMutation({
    mutationFn: () =>
      api.post<{ fgts_balance: number; mock: boolean }>(
        `/financing/${detailQ.data?.process.id}/query-fgts`,
        { cpf: cpfFgts.replace(/\D/g, "") }
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["financing", "customer", cid] }),
  });

  const linksQ = useQuery({
    queryKey: ["financing", "upload-links", detailQ.data?.process.id],
    queryFn: () =>
      api.get<FinancingUploadLink[]>(`/financing/${detailQ.data!.process.id}/upload-links`).then((r) => r.data),
    enabled: Boolean(detailQ.data?.process.id) && canManage,
  });

  const validateM = useMutation({
    mutationFn: (p: { docId: number; approved: boolean; reason?: string }) =>
      api.patch(`/financing/documents/${p.docId}/validate`, {
        approved: p.approved,
        rejection_reason: p.reason ?? null,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["financing", "customer", cid] }),
  });

  useEffect(() => {
    if (detailQ.data?.process.status) {
      setStatusEdit(detailQ.data.process.status);
    }
  }, [detailQ.data?.process.status]);

  if (!Number.isFinite(cid) || cid <= 0) {
    return <p style={{ padding: 24 }}>ID inválido.</p>;
  }

  if (detailQ.isLoading) return <p style={{ padding: 24 }}>Carregando…</p>;

  if (detailQ.isError) {
    const notFound = axios.isAxiosError(detailQ.error) && detailQ.error.response?.status === 404;
    return (
      <div style={{ padding: 24, maxWidth: 560 }}>
        <Link to="/pos-venda/financiamento" style={{ color: "#2563eb" }}>
          ← Dashboard financiamento
        </Link>
        <h1 style={{ marginTop: 16 }}>Cliente #{cid}</h1>
        {!notFound && (
          <p style={{ color: "#b91c1c" }}>Erro ao carregar. Tente novamente ou verifique permissões.</p>
        )}
        {notFound && <p style={{ color: "#64748b" }}>Nenhum processo de financiamento para este cliente.</p>}
        {canManage && notFound && (
          <div style={{ marginTop: 20, display: "flex", flexDirection: "column", gap: 8, maxWidth: 320 }}>
            <label style={{ fontSize: 13 }}>Modalidade</label>
            <select value={modality} onChange={(e) => setModality(e.target.value)}>
              {MODALITIES.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => startM.mutate()}
              disabled={startM.isPending}
              style={{ padding: "10px 14px", background: "#2563eb", color: "#fff", border: "none", borderRadius: 8 }}
            >
              Iniciar processo de financiamento
            </button>
            {startM.isError && <span style={{ color: "#b91c1c", fontSize: 13 }}>Falha ao iniciar.</span>}
          </div>
        )}
      </div>
    );
  }

  if (!detailQ.data) {
    return null;
  }

  const data = detailQ.data!;
  const p = data.process;

  return (
    <div style={{ padding: 24, maxWidth: 900 }}>
      <Link to="/pos-venda/financiamento" style={{ color: "#2563eb" }}>
        ← Dashboard financiamento
      </Link>
      <h1 style={{ marginTop: 12, marginBottom: 8 }}>Financiamento — Cliente #{cid}</h1>
      <p style={{ color: "#64748b", marginBottom: 24 }}>
        Processo #{p.id} · {p.modality} · <strong>{p.status}</strong>
      </p>

      {canManage && (
        <section style={{ marginBottom: 28, padding: 16, background: "#f8fafc", borderRadius: 12 }}>
          <h2 style={{ fontSize: 16, marginBottom: 12 }}>Atualizar status</h2>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-end" }}>
            <div>
              <label style={{ fontSize: 12, display: "block", marginBottom: 4 }}>Status</label>
              <select value={statusEdit} onChange={(e) => setStatusEdit(e.target.value)}>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ flex: 1, minWidth: 200 }}>
              <label style={{ fontSize: 12, display: "block", marginBottom: 4 }}>Notas</label>
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Observações internas / banco"
                style={{ width: "100%", padding: 8 }}
              />
            </div>
            <button
              type="button"
              onClick={() => statusM.mutate()}
              disabled={statusM.isPending}
              style={{ padding: "8px 14px", background: "#0f172a", color: "#fff", border: "none", borderRadius: 8 }}
            >
              Salvar status
            </button>
          </div>
        </section>
      )}

      {canManage && (
        <section style={{ marginBottom: 28, padding: 16, background: "#ecfdf5", borderRadius: 12 }}>
          <h2 style={{ fontSize: 16, marginBottom: 12 }}>Consultar FGTS (mock)</h2>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-end" }}>
            <input
              value={cpfFgts}
              onChange={(e) => setCpfFgts(e.target.value)}
              placeholder="CPF"
              style={{ padding: 8, minWidth: 200 }}
            />
            <button
              type="button"
              onClick={() => fgtsM.mutate()}
              disabled={fgtsM.isPending || !cpfFgts.replace(/\D/g, "")}
              style={{ padding: "8px 14px", background: "#059669", color: "#fff", border: "none", borderRadius: 8 }}
            >
              Consultar FGTS
            </button>
          </div>
          {p.fgts_balance != null && (
            <p style={{ marginTop: 12, fontWeight: 600 }}>
              Saldo registrado: R${" "}
              {Number(p.fgts_balance).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}
            </p>
          )}
        </section>
      )}

      {canManage && linksQ.data && linksQ.data.length > 0 && (
        <section style={{ marginBottom: 28 }}>
          <h2 style={{ fontSize: 16, marginBottom: 8 }}>Links de upload (pendentes / rejeitados)</h2>
          <ul style={{ fontSize: 13, paddingLeft: 18 }}>
            {linksQ.data.map((l) => (
              <li key={l.doc_id} style={{ marginBottom: 6 }}>
                {l.label}:{" "}
                <a href={l.upload_url} target="_blank" rel="noreferrer">
                  abrir link
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section style={{ marginBottom: 28 }}>
        <h2 style={{ fontSize: 16, marginBottom: 12 }}>Documentos</h2>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: "left", borderBottom: "1px solid #e2e8f0" }}>
              <th style={{ padding: 8 }}>Documento</th>
              <th style={{ padding: 8 }}>Status</th>
              {canManage && <th style={{ padding: 8 }}>Ações</th>}
            </tr>
          </thead>
          <tbody>
            {data.documents.map((d) => (
              <tr key={d.id} style={{ borderBottom: "1px solid #f1f5f9" }}>
                <td style={{ padding: 8 }}>{d.label}</td>
                <td style={{ padding: 8 }}>{d.status}</td>
                {canManage && (
                  <td style={{ padding: 8, display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button
                      type="button"
                      style={{ fontSize: 12, padding: "4px 8px" }}
                      onClick={() => validateM.mutate({ docId: d.id, approved: true })}
                    >
                      Validar
                    </button>
                    <button
                      type="button"
                      style={{ fontSize: 12, padding: "4px 8px" }}
                      onClick={() => {
                        const reason = window.prompt("Motivo da rejeição:");
                        if (reason) validateM.mutate({ docId: d.id, approved: false, reason });
                      }}
                    >
                      Rejeitar
                    </button>
                    {d.s3_key && (
                      <span style={{ fontSize: 11, color: "#64748b" }}>S3: {d.s3_key.slice(0, 24)}…</span>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2 style={{ fontSize: 16, marginBottom: 12 }}>Timeline</h2>
        <ul style={{ fontSize: 13, paddingLeft: 18 }}>
          {data.timeline.map((t) => (
            <li key={t.id} style={{ marginBottom: 8 }}>
              <span style={{ color: "#94a3b8" }}>
                {t.created_at ? new Date(t.created_at).toLocaleString("pt-BR") : ""}
              </span>{" "}
              — {t.description}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
