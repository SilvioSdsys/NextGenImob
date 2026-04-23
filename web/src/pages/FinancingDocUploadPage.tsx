/**
 * Upload público de documento da esteira de financiamento.
 * URL: /financiamento/doc-upload/:token — confirma recebimento (S3 em evolução).
 */
import { useState } from "react";
import { useParams } from "react-router-dom";
import { publicApi } from "@/lib/api";

export default function FinancingDocUploadPage() {
  const { token } = useParams<{ token: string }>();
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function confirm() {
    if (!token) return;
    setLoading(true);
    setErr(null);
    setMsg(null);
    try {
      const r = await publicApi.post<{ message: string }>(`/financing/doc-upload/${encodeURIComponent(token)}`);
      setMsg(r.data.message);
    } catch {
      setErr("Link inválido, expirado ou erro no servidor.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", padding: 24, background: "#f1f5f9", fontFamily: "system-ui, sans-serif" }}>
      <div
        style={{
          maxWidth: 440,
          margin: "48px auto",
          background: "#fff",
          borderRadius: 12,
          padding: 24,
          boxShadow: "0 4px 24px rgba(0,0,0,0.06)",
        }}
      >
        <h1 style={{ fontSize: 18, marginBottom: 8 }}>Enviar documento — Financiamento</h1>
        <p style={{ fontSize: 14, color: "#64748b", marginBottom: 20 }}>
          Confirme o envio do arquivo. Em produção, o upload será feito direto para o armazenamento seguro (S3).
        </p>
        <button
          type="button"
          onClick={confirm}
          disabled={loading || !token}
          style={{
            width: "100%",
            padding: "12px 16px",
            borderRadius: 8,
            border: "none",
            background: "#2563eb",
            color: "#fff",
            fontWeight: 600,
            cursor: loading ? "wait" : "pointer",
          }}
        >
          {loading ? "Enviando…" : "Confirmar envio do documento"}
        </button>
        {msg && <p style={{ marginTop: 16, color: "#059669", fontSize: 14 }}>{msg}</p>}
        {err && <p style={{ marginTop: 16, color: "#dc2626", fontSize: 14 }}>{err}</p>}
      </div>
    </div>
  );
}
