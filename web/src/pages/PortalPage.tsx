/**
 * Portal do cliente — acesso por token (sem JWT).
 * Rota: /portal/:token
 */
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { publicApi } from "@/lib/api";
import type { FinancingDetailResponse } from "@/types/financing";
import { FinancingTab } from "@/components/portal/FinancingTab";

export default function PortalPage() {
  const { token } = useParams<{ token: string }>();

  const q = useQuery({
    queryKey: ["financing", "portal", token],
    queryFn: () =>
      publicApi
        .get<FinancingDetailResponse>(`/financing/portal/by-token/${encodeURIComponent(token ?? "")}`)
        .then((r) => r.data),
    enabled: Boolean(token),
    retry: false,
  });

  if (!token) {
    return <p style={{ padding: 24 }}>Link inválido.</p>;
  }

  if (q.isLoading) {
    return <p style={{ padding: 24 }}>Carregando portal…</p>;
  }

  if (q.isError) {
    return (
      <div style={{ padding: 24, maxWidth: 480 }}>
        <h1 style={{ fontSize: 20 }}>Portal do cliente</h1>
        <p style={{ color: "#b91c1c", marginTop: 8 }}>
          Não foi possível carregar o financiamento. Verifique o link ou contate a incorporadora.
        </p>
      </div>
    );
  }

  if (!q.data) return null;

  return (
    <div style={{ minHeight: "100vh", background: "#f8fafc", padding: "24px 16px" }}>
      <div style={{ maxWidth: 800, margin: "0 auto" }}>
        <h1 style={{ fontSize: 22, marginBottom: 8 }}>Portal — Financiamento</h1>
        <p style={{ color: "#64748b", marginBottom: 24, fontSize: 14 }}>
          Acompanhe documentos, status junto ao banco e histórico do processo.
        </p>
        <FinancingTab data={q.data} />
      </div>
    </div>
  );
}
