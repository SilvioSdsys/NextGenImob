import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface SessionRow {
  id: string;
  user_id: number;
  email: string;
  ip: string;
  created_at: string;
}

export default function SessionsPage() {
  const [items, setItems] = useState<SessionRow[]>([]);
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
      const res = await api.get<{ items: SessionRow[] }>("/sessions/all");
      setItems(res.data.items ?? []);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }

  async function revoke(id: string) {
    if (!confirm("Revogar esta sessão?")) return;
    await api.post(`/sessions/${id}/revoke`);
    await load();
  }

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, margin: "0 0 8px" }}>Sessões ativas</h1>
      <p style={{ fontSize: 13, color: "#6b7280", marginBottom: 20 }}>Mock — sessões criadas no login</p>
      {loading ? (
        <p style={{ color: "#9ca3af" }}>Carregando...</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse", background: "white", borderRadius: 12, overflow: "hidden" }}>
          <thead>
            <tr style={{ background: "#f9fafb" }}>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Usuário</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>IP</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Início</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}></th>
            </tr>
          </thead>
          <tbody>
            {items.map((s) => (
              <tr key={s.id} style={{ borderTop: "1px solid #f3f4f6" }}>
                <td style={{ padding: 12, fontSize: 13 }}>
                  {s.email} <span style={{ color: "#9ca3af" }}>(#{s.user_id})</span>
                </td>
                <td style={{ padding: 12, fontSize: 13 }}>{s.ip}</td>
                <td style={{ padding: 12, fontSize: 12 }}>{s.created_at}</td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => void revoke(s.id)}
                    style={{ background: "none", border: "none", color: "#dc2626", cursor: "pointer", fontSize: 12 }}
                  >
                    Revogar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
