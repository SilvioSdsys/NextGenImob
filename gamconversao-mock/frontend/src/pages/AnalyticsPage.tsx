import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface Overview {
  logins_7d: number;
  by_role: Record<string, number>;
}

export default function AnalyticsPage() {
  const [data, setData] = useState<Overview | null>(null);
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
      const res = await api.get<Overview>("/analytics/overview");
      setData(res.data);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, margin: "0 0 8px" }}>Acessos</h1>
      <p style={{ fontSize: 13, color: "#6b7280", marginBottom: 20 }}>KPIs mock de login</p>
      {loading ? (
        <p style={{ color: "#9ca3af" }}>Carregando...</p>
      ) : data ? (
        <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
          <div style={{ background: "white", padding: 20, borderRadius: 12, minWidth: 200, boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}>
            <p style={{ fontSize: 11, color: "#6b7280", margin: 0 }}>Logins (7 dias)</p>
            <p style={{ fontSize: 28, fontWeight: 700, margin: "8px 0 0" }}>{data.logins_7d}</p>
          </div>
          {Object.entries(data.by_role).map(([role, n]) => (
            <div
              key={role}
              style={{ background: "white", padding: 20, borderRadius: 12, minWidth: 160, boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}
            >
              <p style={{ fontSize: 11, color: "#6b7280", margin: 0 }}>{role}</p>
              <p style={{ fontSize: 24, fontWeight: 700, margin: "8px 0 0" }}>{n}</p>
            </div>
          ))}
        </div>
      ) : (
        <p style={{ color: "#9ca3af" }}>Sem dados</p>
      )}
    </div>
  );
}
