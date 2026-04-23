import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { PROPOSAL_STATUS_LABELS, type PaginatedProposals, type Proposal } from "@/types/proposal";

const BRL = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(v || 0);

export default function ProposalsPage() {
  const [items, setItems] = useState<Proposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<string>("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);

  async function fetchData() {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      params.set("page", String(page));
      params.set("page_size", "20");
      if (status) params.set("status", status);
      if (search) params.set("search", search);
      const res = await api.get<PaginatedProposals>(`/proposals/?${params.toString()}`);
      setItems(res.data.items ?? []);
      setPages(res.data.pages || 1);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void fetchData();
  }, [page]);

  const statusLabel = useMemo(() => PROPOSAL_STATUS_LABELS as Record<string, string>, []);

  return (
    <div className="p-4">
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Propostas</h1>
        <button className="rounded border px-3 py-1.5 text-sm hover:bg-gray-50" onClick={() => void fetchData()}>
          Recarregar
        </button>
      </div>

      <div className="mb-4 grid grid-cols-1 gap-2 md:grid-cols-4">
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded border px-2 py-2 text-sm">
          <option value="">Todos status</option>
          {Object.entries(PROPOSAL_STATUS_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por número/lead"
          className="rounded border px-2 py-2 text-sm md:col-span-2"
        />
        <button
          className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          onClick={() => {
            setPage(1);
            void fetchData();
          }}
        >
          Filtrar
        </button>
      </div>

      <div className="overflow-x-auto rounded border">
        <table className="min-w-full text-sm">
          <thead className="bg-gray-50 text-left text-xs uppercase text-gray-500">
            <tr>
              <th className="px-3 py-2"># Proposta</th>
              <th className="px-3 py-2">Lead</th>
              <th className="px-3 py-2">Unidade</th>
              <th className="px-3 py-2">Empreendimento</th>
              <th className="px-3 py-2">Valor Total</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Corretor</th>
              <th className="px-3 py-2">Data</th>
              <th className="px-3 py-2">Ações</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={9} className="px-3 py-4 text-gray-500">
                  Carregando...
                </td>
              </tr>
            )}
            {!loading &&
              items.map((p) => (
                <tr key={p.id} className="border-t">
                  <td className="px-3 py-2">{p.numero_proposta || `PROP-${p.id}`}</td>
                  <td className="px-3 py-2">{p.lead_name || `Lead #${p.lead_id}`}</td>
                  <td className="px-3 py-2">{p.unit_number || `#${p.unit_id}`}</td>
                  <td className="px-3 py-2">{p.development_name || "—"}</td>
                  <td className="px-3 py-2">{BRL(Number(p.total_value))}</td>
                  <td className="px-3 py-2">{statusLabel[p.status] || p.status}</td>
                  <td className="px-3 py-2">#{p.broker_id}</td>
                  <td className="px-3 py-2">{new Date(p.created_at).toLocaleDateString("pt-BR")}</td>
                  <td className="px-3 py-2">
                    <div className="flex gap-2">
                      <button
                        className="rounded border px-2 py-1 text-xs hover:bg-gray-50"
                        onClick={async () => {
                          await api.post(`/proposals/${p.id}/pdf`);
                          alert("PDF gerado (mock).");
                        }}
                      >
                        PDF
                      </button>
                      {p.status === "draft" && (
                        <button
                          className="rounded border border-red-300 px-2 py-1 text-xs text-red-700 hover:bg-red-50"
                          onClick={async () => {
                            await api.post(`/proposals/${p.id}/cancel`);
                            await fetchData();
                          }}
                        >
                          Cancelar
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <div className="mt-4 flex items-center justify-end gap-2">
        <button
          className="rounded border px-3 py-1.5 text-sm disabled:opacity-50"
          onClick={() => setPage((p) => Math.max(1, p - 1))}
          disabled={page <= 1}
        >
          Anterior
        </button>
        <span className="text-sm text-gray-600">
          Página {page} de {pages}
        </span>
        <button
          className="rounded border px-3 py-1.5 text-sm disabled:opacity-50"
          onClick={() => setPage((p) => Math.min(pages, p + 1))}
          disabled={page >= pages}
        >
          Próxima
        </button>
      </div>
    </div>
  );
}
