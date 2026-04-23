import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/lib/api";
import type { CreditTransaction, CreditType } from "@/types/billing";

const TYPES: (CreditType | "")[] = ["", "whatsapp", "serasa", "signature", "ocr", "ai"];

const LABELS: Record<CreditType, string> = {
  whatsapp: "WhatsApp",
  serasa: "Serasa",
  signature: "Assinatura",
  ocr: "OCR",
  ai: "IA",
};

export function CreditHistoryTable() {
  const [filterType, setFilterType] = useState<CreditType | "">("");

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ["billing", "credits", "history", filterType],
    queryFn: () =>
      api
        .get<CreditTransaction[]>("/billing/credits/history", {
          params: filterType ? { credit_type: filterType } : {},
        })
        .then((r) => r.data),
    staleTime: 60_000,
    retry: false,
  });

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-semibold text-slate-900">Histórico de consumo de créditos</h3>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Filtrar por tipo
          <select
            className="rounded-md border border-slate-200 px-2 py-1.5 text-slate-800"
            value={filterType}
            onChange={(e) => setFilterType((e.target.value || "") as CreditType | "")}
          >
            <option value="">Todos</option>
            {TYPES.filter(Boolean).map((t) => (
              <option key={t} value={t}>
                {LABELS[t as CreditType]}
              </option>
            ))}
          </select>
        </label>
      </div>
      {isLoading ? (
        <p className="text-sm text-slate-500">Carregando…</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-slate-500">Nenhuma movimentação.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-slate-600">
                <th className="pb-2 pr-4 font-medium">Data</th>
                <th className="pb-2 pr-4 font-medium">Tipo</th>
                <th className="pb-2 pr-4 font-medium">Qtd</th>
                <th className="pb-2 font-medium">Saldo após</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((tx) => (
                <tr key={tx.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4">{new Date(tx.created_at).toLocaleString("pt-BR")}</td>
                  <td className="py-2 pr-4">{LABELS[tx.credit_type] ?? tx.credit_type}</td>
                  <td className={`py-2 pr-4 font-medium ${tx.amount < 0 ? "text-red-600" : "text-emerald-600"}`}>
                    {tx.amount > 0 ? `+${tx.amount}` : tx.amount}
                  </td>
                  <td className="py-2">{tx.balance_after}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
