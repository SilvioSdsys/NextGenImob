import type { Invoice } from "@/types/billing";

interface InvoicesTableProps {
  invoices: Invoice[];
}

export function InvoicesTable({ invoices }: InvoicesTableProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h3 className="mb-4 font-semibold text-slate-900">Histórico de faturas</h3>
      {invoices.length === 0 ? (
        <p className="text-sm text-slate-500">Nenhuma fatura listada.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-slate-600">
                <th className="pb-2 pr-4 font-medium">Vencimento</th>
                <th className="pb-2 pr-4 font-medium">Valor</th>
                <th className="pb-2 pr-4 font-medium">Status</th>
                <th className="pb-2 font-medium">Ação</th>
              </tr>
            </thead>
            <tbody>
              {invoices.map((inv) => (
                <tr key={inv.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4">
                    {new Date(inv.due_date).toLocaleDateString("pt-BR")}
                    {inv.mock && <span className="ml-2 text-xs text-amber-700">(mock)</span>}
                  </td>
                  <td className="py-2 pr-4 font-medium">
                    {inv.amount_brl.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                  </td>
                  <td className="py-2 pr-4 capitalize">{inv.status}</td>
                  <td className="py-2">
                    {inv.invoice_url ? (
                      <a href={inv.invoice_url} target="_blank" rel="noreferrer" className="text-blue-600 underline">
                        Download
                      </a>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
