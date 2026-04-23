import { useEffect, useState, type CSSProperties } from "react";
import { authApi } from "@/lib/api";

export interface TenantBrokerUser {
  id: number;
  full_name: string;
  email?: string;
  roles?: string[];
}

interface OwnerFilterProps {
  value: number | null;
  onChange: (id: number | null) => void;
  inputBaseStyle: CSSProperties;
}

export function OwnerFilter({ value, onChange, inputBaseStyle }: OwnerFilterProps) {
  const [users, setUsers] = useState<TenantBrokerUser[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    authApi
      .get<TenantBrokerUser[]>("/users", { params: { pipeline: true } })
      .then((res) => {
        if (!cancelled) setUsers(Array.isArray(res.data) ? res.data : []);
      })
      .catch(() => {
        if (!cancelled) setUsers([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <select
      style={{ ...inputBaseStyle, minWidth: 160, maxWidth: 220 }}
      value={value ?? ""}
      disabled={loading}
      onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
      aria-label="Filtrar por responsável"
    >
      <option value="">Responsável</option>
      {users.map((u) => (
        <option key={u.id} value={u.id}>
          {u.full_name || `Usuário ${u.id}`}
        </option>
      ))}
    </select>
  );
}
