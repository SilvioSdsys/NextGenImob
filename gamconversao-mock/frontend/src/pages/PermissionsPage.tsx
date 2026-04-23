import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface PermRow {
  resource: string;
  action: string;
  description: string;
}

export default function PermissionsPage() {
  const [rows, setRows] = useState<PermRow[]>([]);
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
      const res = await api.get<{ items: PermRow[] } | PermRow[]>("/permissions");
      const data = res.data;
      setRows(Array.isArray(data) ? data : data.items ?? []);
    } catch {
      setRows([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, margin: "0 0 8px" }}>Permissões</h1>
      <p style={{ fontSize: 13, color: "#6b7280", marginBottom: 20 }}>Catálogo recurso:ação</p>
      {loading ? (
        <p style={{ color: "#9ca3af" }}>Carregando...</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse", background: "white", borderRadius: 12, overflow: "hidden" }}>
          <thead>
            <tr style={{ background: "#f9fafb" }}>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Recurso</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Ação</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Descrição</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p, i) => (
              <tr key={`${p.resource}:${p.action}:${i}`} style={{ borderTop: "1px solid #f3f4f6" }}>
                <td style={{ padding: 12, fontFamily: "monospace", fontSize: 13 }}>{p.resource}</td>
                <td style={{ padding: 12, fontFamily: "monospace", fontSize: 13 }}>{p.action}</td>
                <td style={{ padding: 12, color: "#4b5563", fontSize: 13 }}>{p.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
