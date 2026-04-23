import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface AuditItem {
  id: number;
  action: string;
  actor_user_id: number | null;
  detail: Record<string, unknown>;
  created_at: string;
}

export default function AuditLogPage() {
  const [items, setItems] = useState<AuditItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void load();
    const h = () => void load();
    window.addEventListener("token-ready", h);
    return () => window.removeEventListener("token-ready", h);
  }, []);

  async function load() {
    setLoading(true);
    try {
      const res = await api.get<{ items: AuditItem[]; total: number }>("/audit-logs");
      setItems(res.data.items ?? []);
      setTotal(res.data.total ?? 0);
    } catch {
      setItems([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }

  function exportCsv() {
    const header = "id,action,actor_user_id,created_at,detail\n";
    const body = items
      .map((i) => `${i.id},"${i.action}",${i.actor_user_id ?? ""},${i.created_at},"${JSON.stringify(i.detail).replace(/"/g, '""')}"`)
      .join("\n");
    const blob = new Blob([header + body], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "audit-log.csv";
    a.click();
  }

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div>
          <h1 style={{ fontSize: 20, fontWeight: 700, margin: 0 }}>Audit Log</h1>
          <p style={{ fontSize: 13, color: "#6b7280", margin: "4px 0 0" }}>Total: {total}</p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          style={{
            padding: "8px 14px",
            borderRadius: 8,
            border: "1px solid #e5e7eb",
            background: "white",
            cursor: "pointer",
            fontSize: 13,
          }}
        >
          Exportar CSV
        </button>
      </div>
      {loading ? (
        <p style={{ color: "#9ca3af" }}>Carregando...</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse", background: "white", borderRadius: 12, overflow: "hidden" }}>
          <thead>
            <tr style={{ background: "#f9fafb" }}>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Quando</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Ação</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Ator</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Detalhe</th>
            </tr>
          </thead>
          <tbody>
            {items.map((i) => (
              <tr key={i.id} style={{ borderTop: "1px solid #f3f4f6" }}>
                <td style={{ padding: 12, fontSize: 12 }}>{i.created_at}</td>
                <td style={{ padding: 12, fontSize: 13 }}>{i.action}</td>
                <td style={{ padding: 12, fontSize: 13 }}>{i.actor_user_id ?? "—"}</td>
                <td style={{ padding: 12, fontSize: 11, color: "#6b7280", maxWidth: 360, wordBreak: "break-all" }}>
                  {JSON.stringify(i.detail)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
