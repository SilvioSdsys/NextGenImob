import { useEffect, useState } from "react";
import { api } from "../lib/api";

type Tab = "basico" | "pessoal" | "profissional" | "endereco";

interface User {
  id: number;
  full_name: string;
  email: string;
  roles: string[];
  is_active: boolean;
  data_nascimento?: string | null;
  cpf?: string | null;
  rg?: string | null;
  rg_orgao_emissor?: string | null;
  rg_uf?: string | null;
  rg_data_emissao?: string | null;
  creci?: string | null;
  creci_uf?: string | null;
  creci_validade?: string | null;
  telefone_celular?: string | null;
  telefone_comercial?: string | null;
  whatsapp?: string | null;
  cep?: string | null;
  logradouro?: string | null;
  numero?: string | null;
  complemento?: string | null;
  bairro?: string | null;
  cidade?: string | null;
  uf?: string | null;
}

const EMPTY_FORM = {
  full_name: "",
  email: "",
  role: "broker",
  password: "",
  data_nascimento: "",
  cpf: "",
  rg: "",
  rg_orgao_emissor: "",
  rg_uf: "",
  rg_data_emissao: "",
  creci: "",
  creci_uf: "",
  creci_validade: "",
  telefone_celular: "",
  telefone_comercial: "",
  whatsapp: "",
  cep: "",
  logradouro: "",
  numero: "",
  complemento: "",
  bairro: "",
  cidade: "",
  uf: "",
};

function onlyDigits(v: string) {
  return v.replace(/\D/g, "");
}
function formatCpf(v: string) {
  const d = onlyDigits(v).slice(0, 11);
  if (d.length <= 3) return d;
  if (d.length <= 6) return `${d.slice(0, 3)}.${d.slice(3)}`;
  if (d.length <= 9) return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6)}`;
  return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9)}`;
}
function formatPhone(v: string) {
  const d = onlyDigits(v).slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}
function formatCep(v: string) {
  const d = onlyDigits(v).slice(0, 8);
  if (d.length <= 5) return d;
  return `${d.slice(0, 5)}-${d.slice(5)}`;
}

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [modal, setModal] = useState<{ open: boolean; user: User | null }>({ open: false, user: null });
  const [tab, setTab] = useState<Tab>("basico");
  const [form, setForm] = useState({ ...EMPTY_FORM });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [loadingCep, setLoadingCep] = useState(false);

  useEffect(() => {
    void load();
    const onReady = () => void load();
    window.addEventListener("token-ready", onReady);
    return () => window.removeEventListener("token-ready", onReady);
  }, []);

  async function load() {
    setLoading(true);
    setLoadError("");
    try {
      const res = await api.get<User[] | { items?: User[] }>("/users", { timeout: 8000 });
      const data = res.data;
      setUsers(Array.isArray(data) ? data : Array.isArray(data?.items) ? data.items : []);
    } catch (e: unknown) {
      const err = e as { response?: { status?: number; data?: { detail?: unknown } } };
      const status = err?.response?.status;
      const detail = err?.response?.data?.detail;
      if (status === 401) setLoadError("Sessão expirada ou token inválido.");
      else if (typeof detail === "string" && detail.trim()) setLoadError(detail);
      else setLoadError("Não foi possível carregar usuários agora.");
      setUsers([]);
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setForm({ ...EMPTY_FORM });
    setTab("basico");
    setError("");
    setModal({ open: true, user: null });
  }

  function openEdit(u: User) {
    setForm({
      ...EMPTY_FORM,
      full_name: u.full_name ?? "",
      email: u.email ?? "",
      role: u.roles?.[0] ?? "broker",
      data_nascimento: u.data_nascimento ?? "",
      cpf: u.cpf ?? "",
      rg: u.rg ?? "",
      rg_orgao_emissor: u.rg_orgao_emissor ?? "",
      rg_uf: u.rg_uf ?? "",
      rg_data_emissao: u.rg_data_emissao ?? "",
      creci: u.creci ?? "",
      creci_uf: u.creci_uf ?? "",
      creci_validade: u.creci_validade ?? "",
      telefone_celular: u.telefone_celular ?? "",
      telefone_comercial: u.telefone_comercial ?? "",
      whatsapp: u.whatsapp ?? "",
      cep: u.cep ?? "",
      logradouro: u.logradouro ?? "",
      numero: u.numero ?? "",
      complemento: u.complemento ?? "",
      bairro: u.bairro ?? "",
      cidade: u.cidade ?? "",
      uf: u.uf ?? "",
    });
    setTab("basico");
    setError("");
    setModal({ open: true, user: u });
  }

  async function buscarCep() {
    const digits = onlyDigits(form.cep);
    if (digits.length !== 8) return;
    setLoadingCep(true);
    try {
      const res = await api.get(`/cep/${digits}`);
      setForm((p) => ({
        ...p,
        cep: res.data.cep ?? p.cep,
        logradouro: res.data.logradouro ?? p.logradouro,
        bairro: res.data.bairro ?? p.bairro,
        cidade: res.data.cidade ?? p.cidade,
        uf: res.data.uf ?? p.uf,
      }));
    } catch {
      setError("CEP não encontrado.");
    } finally {
      setLoadingCep(false);
    }
  }

  async function save() {
    if (!form.full_name || !form.email) {
      setError("Nome e e-mail obrigatórios");
      return;
    }
    if (!modal.user && !form.password) {
      setError("Senha obrigatória");
      return;
    }
    setSaving(true);
    setError("");
    const payload = {
      full_name: form.full_name,
      email: form.email,
      role: form.role,
      password: form.password,
      data_nascimento: form.data_nascimento || null,
      cpf: form.cpf || null,
      rg: form.rg || null,
      rg_orgao_emissor: form.rg_orgao_emissor || null,
      rg_uf: form.rg_uf || null,
      rg_data_emissao: form.rg_data_emissao || null,
      creci: form.creci || null,
      creci_uf: form.creci_uf || null,
      creci_validade: form.creci_validade || null,
      telefone_celular: form.telefone_celular || null,
      telefone_comercial: form.telefone_comercial || null,
      whatsapp: form.whatsapp || null,
      cep: form.cep || null,
      logradouro: form.logradouro || null,
      numero: form.numero || null,
      complemento: form.complemento || null,
      bairro: form.bairro || null,
      cidade: form.cidade || null,
      uf: form.uf || null,
    };
    try {
      if (modal.user) await api.patch(`/users/${modal.user.id}`, payload);
      else await api.post("/users", payload);
      setModal({ open: false, user: null });
      await load();
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: unknown } } };
      const d = err?.response?.data?.detail;
      setError(typeof d === "string" ? d : "Erro ao salvar");
    } finally {
      setSaving(false);
    }
  }

  async function deactivate(id: number) {
    if (!confirm("Desativar este usuário?")) return;
    await api.delete(`/users/${id}`);
    await load();
  }

  async function resetPassword(id: number) {
    await api.post(`/users/${id}/reset-password`);
    alert("Link de reset enviado (mock).");
  }

  const roleLabel: Record<string, string> = { admin: "Admin", manager: "Gerente", broker: "Corretor", super_admin: "Super Admin" };

  const field = (label: string, key: keyof typeof form, opts: { type?: string; mask?: (v: string) => string } = {}) => (
    <div style={{ marginBottom: 12 }}>
      <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>{label}</label>
      <input
        type={opts.type ?? "text"}
        value={form[key]}
        onChange={(e) => setForm((p) => ({ ...p, [key]: opts.mask ? opts.mask(e.target.value) : e.target.value }))}
        style={{ width: "100%", border: "1px solid #d1d5db", borderRadius: 8, padding: "8px 12px", fontSize: 14, boxSizing: "border-box" }}
      />
    </div>
  );

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div>
          <h1 style={{ fontSize: 20, fontWeight: 700, margin: 0 }}>Usuários</h1>
          <p style={{ fontSize: 13, color: "#6b7280", margin: "4px 0 0" }}>CRUD completo com dados pessoais, profissionais e endereço</p>
        </div>
        <button type="button" onClick={openCreate} style={{ background: "#2563eb", color: "white", border: "none", padding: "8px 16px", borderRadius: 8, fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
          + Novo usuário
        </button>
      </div>
      {loadError && <div style={{ marginBottom: 12, border: "1px solid #fecaca", background: "#fef2f2", color: "#b91c1c", padding: "10px 12px", borderRadius: 8, fontSize: 13 }}>{loadError}</div>}

      <table style={{ width: "100%", borderCollapse: "collapse", background: "white", borderRadius: 12, overflow: "hidden", boxShadow: "0 1px 3px rgba(0,0,0,0.08)" }}>
        <thead>
          <tr style={{ background: "#f9fafb", borderBottom: "1px solid #e5e7eb" }}>
            {["Nome", "E-mail", "Perfil", "Status", "Ações"].map((h) => (
              <th key={h} style={{ padding: "10px 16px", textAlign: "left", fontSize: 11, fontWeight: 700, color: "#6b7280", textTransform: "uppercase", letterSpacing: "0.05em" }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading && <tr><td colSpan={5} style={{ padding: 40, textAlign: "center", color: "#9ca3af" }}>Carregando...</td></tr>}
          {!loading && users.map((u) => (
            <tr key={u.id} style={{ borderBottom: "1px solid #f3f4f6" }}>
              <td style={{ padding: "12px 16px", fontWeight: 500, fontSize: 14 }}>{u.full_name}</td>
              <td style={{ padding: "12px 16px", color: "#6b7280", fontSize: 13 }}>{u.email}</td>
              <td style={{ padding: "12px 16px", fontSize: 12 }}>{roleLabel[u.roles?.[0] ?? "broker"]}</td>
              <td style={{ padding: "12px 16px", fontSize: 12 }}>{u.is_active ? "Ativo" : "Inativo"}</td>
              <td style={{ padding: "12px 16px" }}>
                <div style={{ display: "flex", gap: 12 }}>
                  <button type="button" onClick={() => openEdit(u)} style={{ background: "none", border: "none", color: "#2563eb", fontSize: 12, cursor: "pointer", fontWeight: 500 }}>Editar</button>
                  <button type="button" onClick={() => void resetPassword(u.id)} style={{ background: "none", border: "none", color: "#6b7280", fontSize: 12, cursor: "pointer" }}>Reset senha</button>
                  {u.is_active && <button type="button" onClick={() => void deactivate(u.id)} style={{ background: "none", border: "none", color: "#dc2626", fontSize: 12, cursor: "pointer" }}>Desativar</button>}
                </div>
              </td>
            </tr>
          ))}
          {!loading && users.length === 0 && <tr><td colSpan={5} style={{ padding: 40, textAlign: "center", color: "#9ca3af" }}>Nenhum usuário encontrado</td></tr>}
        </tbody>
      </table>

      {modal.open && (
        <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.4)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 50 }}>
          <div style={{ background: "white", borderRadius: 16, padding: 24, width: 760, maxHeight: "90vh", overflowY: "auto", boxShadow: "0 20px 60px rgba(0,0,0,0.2)" }}>
            <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 12 }}>{modal.user ? "Editar usuário" : "Novo usuário"}</h2>
            <div style={{ display: "flex", borderBottom: "1px solid #e5e7eb", marginBottom: 16 }}>
              {[
                ["basico", "Básico"],
                ["pessoal", "Pessoal"],
                ["profissional", "Profissional"],
                ["endereco", "Endereço"],
              ].map(([k, label]) => (
                <button key={k} type="button" onClick={() => setTab(k as Tab)} style={{ padding: "8px 12px", border: "none", background: "none", borderBottom: tab === k ? "2px solid #2563eb" : "2px solid transparent", color: tab === k ? "#2563eb" : "#6b7280", cursor: "pointer" }}>
                  {label}
                </button>
              ))}
            </div>

            {tab === "basico" && (
              <div>
                {field("Nome completo", "full_name")}
                {field("E-mail", "email", { type: "email" })}
                {!modal.user && field("Senha inicial", "password", { type: "password" })}
                <div style={{ marginBottom: 12 }}>
                  <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Perfil</label>
                  <select value={form.role} onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))} style={{ width: "100%", border: "1px solid #d1d5db", borderRadius: 8, padding: "8px 12px", fontSize: 14 }}>
                    <option value="broker">Corretor</option>
                    <option value="manager">Gerente</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>
              </div>
            )}
            {tab === "pessoal" && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                {field("Data de nascimento", "data_nascimento", { type: "date" })}
                {field("CPF", "cpf", { mask: formatCpf })}
                {field("RG", "rg")}
                {field("Órgão emissor", "rg_orgao_emissor")}
                {field("UF RG", "rg_uf")}
                {field("Data emissão RG", "rg_data_emissao", { type: "date" })}
              </div>
            )}
            {tab === "profissional" && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                {field("CRECI", "creci")}
                {field("UF CRECI", "creci_uf")}
                {field("Validade CRECI", "creci_validade", { type: "date" })}
                {field("Telefone celular", "telefone_celular", { mask: formatPhone })}
                {field("Telefone comercial", "telefone_comercial", { mask: formatPhone })}
                {field("WhatsApp", "whatsapp", { mask: formatPhone })}
              </div>
            )}
            {tab === "endereco" && (
              <div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: 8, alignItems: "end" }}>
                  {field("CEP", "cep", { mask: formatCep })}
                  <button type="button" onClick={() => void buscarCep()} disabled={loadingCep} style={{ height: 36, border: "1px solid #d1d5db", background: "#f9fafb", borderRadius: 8, padding: "0 12px", cursor: "pointer" }}>
                    {loadingCep ? "..." : "Buscar CEP"}
                  </button>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                  {field("Logradouro", "logradouro")}
                  {field("Número", "numero")}
                  {field("Complemento", "complemento")}
                  {field("Bairro", "bairro")}
                  {field("Cidade", "cidade")}
                  {field("UF", "uf")}
                </div>
              </div>
            )}

            {error && <p style={{ color: "#dc2626", fontSize: 12, marginBottom: 12 }}>{error}</p>}
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <button type="button" onClick={() => setModal({ open: false, user: null })} style={{ padding: "8px 16px", borderRadius: 8, border: "1px solid #e5e7eb", background: "white", fontSize: 13, cursor: "pointer" }}>Cancelar</button>
              <button type="button" onClick={() => void save()} disabled={saving} style={{ padding: "8px 16px", borderRadius: 8, background: "#2563eb", color: "white", border: "none", fontSize: 13, fontWeight: 600, cursor: "pointer", opacity: saving ? 0.6 : 1 }}>
                {saving ? "Salvando..." : "Salvar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
