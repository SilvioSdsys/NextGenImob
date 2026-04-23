import { useEffect, useState } from "react";
import { api } from "../lib/api";

interface RoleRow {
  id: number;
  name: string;
  description: string;
  permissions?: string[];
}

export default function RolesPage() {
  const [roles, setRoles] = useState<RoleRow[]>([]);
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
      const res = await api.get<RoleRow[]>("/roles");
      setRoles(Array.isArray(res.data) ? res.data : []);
    } catch {
      setRoles([]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, margin: "0 0 8px" }}>Papéis</h1>
      <p style={{ fontSize: 13, color: "#6b7280", marginBottom: 20 }}>Perfis e permissões associadas (mock)</p>
      {loading ? (
        <p style={{ color: "#9ca3af" }}>Carregando...</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse", background: "white", borderRadius: 12, overflow: "hidden" }}>
          <thead>
            <tr style={{ background: "#f9fafb" }}>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Papel</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Descrição</th>
              <th style={{ textAlign: "left", padding: 12, fontSize: 11, color: "#6b7280" }}>Permissões (amostra)</th>
            </tr>
          </thead>
          <tbody>
            {roles.map((r) => (
              <tr key={r.id} style={{ borderTop: "1px solid #f3f4f6" }}>
                <td style={{ padding: 12, fontWeight: 600 }}>{r.name}</td>
                <td style={{ padding: 12, color: "#4b5563" }}>{r.description}</td>
                <td style={{ padding: 12, fontSize: 12, color: "#6b7280" }}>
                  {(r.permissions ?? []).slice(0, 6).join(", ")}
                  {(r.permissions?.length ?? 0) > 6 ? "…" : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
