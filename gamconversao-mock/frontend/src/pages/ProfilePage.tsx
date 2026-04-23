import { Eye, EyeOff } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { api } from "../lib/api";

type ProfileTab = "pessoal" | "profissional" | "endereco" | "seguranca";

interface UserProfile {
  id?: number;
  full_name?: string | null;
  email?: string | null;
  roles?: string[];
  tenant_id?: number;
  is_active?: boolean;
  created_at?: string;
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

const UFS = [
  "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS",
  "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC",
  "SE", "SP", "TO",
];

const ORGAOS_EMISSORES = [
  "SSP", "DETRAN", "IFP", "SESP", "SDS", "PC", "PM", "IML", "CRM",
  "CREA", "CFM", "OAB", "Outros",
];

const EMPTY_PROFILE: UserProfile = {
  full_name: "",
  email: "",
  data_nascimento: null,
  cpf: null,
  rg: null,
  rg_orgao_emissor: null,
  rg_uf: null,
  rg_data_emissao: null,
  creci: null,
  creci_uf: null,
  creci_validade: null,
  telefone_celular: null,
  telefone_comercial: null,
  whatsapp: null,
  cep: null,
  logradouro: null,
  numero: null,
  complemento: null,
  bairro: null,
  cidade: null,
  uf: null,
};

function validarCPF(cpf: string): boolean {
  const digits = cpf.replace(/\D/g, "");
  if (digits.length !== 11 || /^(\d)\1+$/.test(digits)) return false;
  let sum = 0;
  for (let i = 0; i < 9; i += 1) sum += Number.parseInt(digits[i], 10) * (10 - i);
  let rev = 11 - (sum % 11);
  if (rev >= 10) rev = 0;
  if (rev !== Number.parseInt(digits[9], 10)) return false;
  sum = 0;
  for (let i = 0; i < 10; i += 1) sum += Number.parseInt(digits[i], 10) * (11 - i);
  rev = 11 - (sum % 11);
  if (rev >= 10) rev = 0;
  return rev === Number.parseInt(digits[10], 10);
}

function validarRG(rg: string): boolean {
  return /^[A-Za-z0-9.\-]{5,14}$/.test(rg.trim());
}

function formatarCPF(v: string): string {
  const d = v.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 3) return d;
  if (d.length <= 6) return `${d.slice(0, 3)}.${d.slice(3)}`;
  if (d.length <= 9) return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6)}`;
  return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9)}`;
}

function formatarTelefone(v: string): string {
  const d = v.replace(/\D/g, "").slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

function formatarCEP(v: string): string {
  const d = v.replace(/\D/g, "").slice(0, 8);
  if (d.length <= 5) return d;
  return `${d.slice(0, 5)}-${d.slice(5)}`;
}

export default function ProfilePage() {
  const [tab, setTab] = useState<ProfileTab>("pessoal");
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [success, setSuccess] = useState("");
  const [buscandoCep, setBuscandoCep] = useState(false);

  const [senhaAtual, setSenhaAtual] = useState("");
  const [novaSenha, setNovaSenha] = useState("");
  const [confirmSenha, setConfirmSenha] = useState("");
  const [showSenhas, setShowSenhas] = useState({ atual: false, nova: false, confirm: false });

  useEffect(() => {
    void loadProfile();
  }, []);

  async function loadProfile() {
    try {
      const res = await api.get<UserProfile>("/users/me");
      setProfile({ ...EMPTY_PROFILE, ...res.data });
    } catch {
      setProfile({ ...EMPTY_PROFILE });
    }
  }

  function update(field: keyof UserProfile, value: string) {
    setProfile((p) => ({ ...(p ?? EMPTY_PROFILE), [field]: value }));
    setErrors((e) => {
      const n = { ...e };
      delete n[field];
      return n;
    });
  }

  async function buscarCEP(cep: string) {
    const digits = cep.replace(/\D/g, "");
    if (digits.length !== 8) return;
    setBuscandoCep(true);
    try {
      const res = await api.get(`/cep/${digits}`);
      setProfile((p) => ({
        ...(p ?? EMPTY_PROFILE),
        logradouro: res.data.logradouro ?? "",
        bairro: res.data.bairro ?? "",
        cidade: res.data.cidade ?? "",
        uf: res.data.uf ?? "",
        cep: res.data.cep ?? p?.cep ?? "",
      }));
    } catch {
      setErrors((e) => ({ ...e, cep: "CEP não encontrado" }));
    } finally {
      setBuscandoCep(false);
    }
  }

  function validar(): boolean {
    if (!profile) return false;
    const errs: Record<string, string> = {};
    if (profile.cpf && !validarCPF(profile.cpf)) errs.cpf = "CPF inválido";
    if (profile.rg && !validarRG(profile.rg)) errs.rg = "RG inválido";
    if (profile.data_nascimento) {
      const dt = new Date(profile.data_nascimento);
      const hoje = new Date();
      const idade = (hoje.getTime() - dt.getTime()) / (1000 * 60 * 60 * 24 * 365.25);
      if (idade < 18) errs.data_nascimento = "Usuário deve ter 18 anos ou mais";
      if (idade > 100) errs.data_nascimento = "Data de nascimento inválida";
    }
    setErrors(errs);
    return Object.keys(errs).length === 0;
  }

  async function salvar() {
    if (!profile || !validar()) return;
    setSaving(true);
    setSuccess("");
    try {
      await api.patch("/users/me", profile);
      setSuccess("Perfil atualizado com sucesso!");
      setTimeout(() => setSuccess(""), 4000);
      await loadProfile();
    } catch (e: any) {
      setErrors({ geral: e?.response?.data?.detail ?? "Erro ao salvar" });
    } finally {
      setSaving(false);
    }
  }

  async function alterarSenha() {
    const errs: Record<string, string> = {};
    if (!senhaAtual) errs.senhaAtual = "Informe a senha atual";
    if (!novaSenha || novaSenha.length < 8) errs.novaSenha = "Mínimo 8 caracteres";
    if (novaSenha !== confirmSenha) errs.confirmSenha = "Senhas não conferem";
    setErrors(errs);
    if (Object.keys(errs).length > 0) return;
    setSaving(true);
    try {
      await api.patch("/users/me/password", {
        current_password: senhaAtual,
        new_password: novaSenha,
      });
      setSenhaAtual("");
      setNovaSenha("");
      setConfirmSenha("");
      setSuccess("Senha alterada com sucesso!");
      setTimeout(() => setSuccess(""), 4000);
    } catch (e: any) {
      setErrors({ senhaAtual: e?.response?.data?.detail ?? "Senha atual incorreta" });
    } finally {
      setSaving(false);
    }
  }

  if (!profile) return <div style={{ padding: 40, color: "#9ca3af" }}>Carregando...</div>;

  const tabStyle = (t: ProfileTab): React.CSSProperties => ({
    padding: "8px 16px",
    border: "none",
    background: "none",
    cursor: "pointer",
    fontSize: 14,
    fontWeight: tab === t ? 600 : 400,
    color: tab === t ? "#2563eb" : "#6b7280",
    borderBottom: tab === t ? "2px solid #2563eb" : "2px solid transparent",
  });

  const field = (
    label: string,
    key: keyof UserProfile,
    opts: {
      type?: string;
      mask?: (v: string) => string;
      hint?: string;
      required?: boolean;
      onBlur?: () => void;
      disabled?: boolean;
    } = {}
  ) => (
    <div style={{ marginBottom: 16 }}>
      <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>
        {label}
        {opts.required && <span style={{ color: "#dc2626" }}> *</span>}
      </label>
      <input
        type={opts.type ?? "text"}
        value={(profile[key] as string | null) ?? ""}
        disabled={opts.disabled}
        onChange={(e) => update(key, opts.mask ? opts.mask(e.target.value) : e.target.value)}
        onBlur={opts.onBlur}
        style={{
          width: "100%",
          border: `1px solid ${errors[key] ? "#dc2626" : "#d1d5db"}`,
          borderRadius: 8,
          padding: "8px 12px",
          fontSize: 14,
          boxSizing: "border-box",
          outline: "none",
          background: opts.disabled ? "#f9fafb" : "white",
        }}
      />
      {errors[key] && <p style={{ color: "#dc2626", fontSize: 11, marginTop: 3 }}>{errors[key]}</p>}
      {opts.hint && !errors[key] && <p style={{ color: "#9ca3af", fontSize: 11, marginTop: 3 }}>{opts.hint}</p>}
    </div>
  );

  const select = (label: string, key: keyof UserProfile, options: string[], placeholder = "Selecione") => (
    <div style={{ marginBottom: 16 }}>
      <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>{label}</label>
      <select
        value={(profile[key] as string | null) ?? ""}
        onChange={(e) => update(key, e.target.value)}
        style={{ width: "100%", border: "1px solid #d1d5db", borderRadius: 8, padding: "8px 12px", fontSize: 14 }}
      >
        <option value="">{placeholder}</option>
        {options.map((o) => (
          <option key={o} value={o}>{o}</option>
        ))}
      </select>
    </div>
  );

  const passwordField = (
    label: string,
    key: "senhaAtual" | "novaSenha" | "confirmSenha",
    value: string,
    setValue: (v: string) => void,
    show: boolean,
    toggle: () => void,
    hint?: string
  ) => (
    <div style={{ marginBottom: 16 }}>
      <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>{label}</label>
      <div style={{ position: "relative" }}>
        <input
          type={show ? "text" : "password"}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          style={{
            width: "100%",
            border: `1px solid ${errors[key] ? "#dc2626" : "#d1d5db"}`,
            borderRadius: 8,
            padding: "8px 40px 8px 12px",
            fontSize: 14,
            boxSizing: "border-box",
          }}
        />
        <button
          type="button"
          onClick={toggle}
          style={{
            position: "absolute",
            right: 10,
            top: "50%",
            transform: "translateY(-50%)",
            background: "none",
            border: "none",
            cursor: "pointer",
            color: "#9ca3af",
          }}
          aria-label={show ? "Ocultar senha" : "Mostrar senha"}
        >
          {show ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
      {errors[key] && <p style={{ color: "#dc2626", fontSize: 11, marginTop: 3 }}>{errors[key]}</p>}
      {hint && !errors[key] && <p style={{ color: "#9ca3af", fontSize: 11, marginTop: 3 }}>{hint}</p>}
    </div>
  );

  const grid2 = (children: ReactNode[]) => (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0 16px" }}>{children}</div>
  );

  return (
    <div style={{ padding: 24, fontFamily: "Inter, system-ui, sans-serif", maxWidth: 700 }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 4 }}>Meu Perfil</h1>
      <p style={{ fontSize: 13, color: "#6b7280", marginBottom: 24 }}>
        Mantenha seus dados atualizados para documentação e contato
      </p>

      <div style={{ display: "flex", borderBottom: "1px solid #e5e7eb", marginBottom: 24 }}>
        <button type="button" style={tabStyle("pessoal")} onClick={() => setTab("pessoal")}>Dados Pessoais</button>
        <button type="button" style={tabStyle("profissional")} onClick={() => setTab("profissional")}>Dados Profissionais</button>
        <button type="button" style={tabStyle("endereco")} onClick={() => setTab("endereco")}>Endereço</button>
        <button type="button" style={tabStyle("seguranca")} onClick={() => setTab("seguranca")}>Segurança</button>
      </div>

      {success && (
        <div style={{ background: "#d1fae5", color: "#065f46", padding: "10px 14px", borderRadius: 8, marginBottom: 16, fontSize: 13 }}>
          {success}
        </div>
      )}
      {errors.geral && (
        <div style={{ background: "#fee2e2", color: "#991b1b", padding: "10px 14px", borderRadius: 8, marginBottom: 16, fontSize: 13 }}>
          {errors.geral}
        </div>
      )}

      {tab === "pessoal" && (
        <div>
          {field("Nome completo", "full_name", { required: true })}
          {field("Data de nascimento", "data_nascimento", { type: "date" })}
          {grid2([
            field("CPF", "cpf", { mask: formatarCPF, hint: "Somente números — validação automática" }),
            field("E-mail", "email", { type: "email", disabled: true }),
          ])}
          {grid2([
            field("RG", "rg", { hint: "Número sem pontuação" }),
            select("Órgão emissor", "rg_orgao_emissor", ORGAOS_EMISSORES, "Selecione o órgão"),
          ])}
          {grid2([
            select("UF do RG", "rg_uf", UFS, "UF"),
            field("Data de emissão do RG", "rg_data_emissao", { type: "date" }),
          ])}
        </div>
      )}

      {tab === "profissional" && (
        <div>
          {grid2([
            field("CRECI", "creci", { hint: "Número do registro profissional" }),
            select("UF do CRECI", "creci_uf", UFS, "UF"),
          ])}
          {field("Validade do CRECI", "creci_validade", { type: "date" })}
          {grid2([
            field("Telefone celular", "telefone_celular", { mask: formatarTelefone, hint: "(DDD) 9XXXX-XXXX" }),
            field("Telefone comercial", "telefone_comercial", { mask: formatarTelefone, hint: "(DDD) XXXX-XXXX" }),
          ])}
          {field("WhatsApp", "whatsapp", { mask: formatarTelefone, hint: "Pode ser igual ao celular" })}
        </div>
      )}

      {tab === "endereco" && (
        <div>
          <div style={{ marginBottom: 16 }}>
            <label style={{ fontSize: 12, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>CEP</label>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                value={profile.cep ?? ""}
                onChange={(e) => update("cep", formatarCEP(e.target.value))}
                onBlur={() => {
                  void buscarCEP(profile.cep ?? "");
                }}
                placeholder="00000-000"
                style={{
                  flex: 1,
                  border: `1px solid ${errors.cep ? "#dc2626" : "#d1d5db"}`,
                  borderRadius: 8,
                  padding: "8px 12px",
                  fontSize: 14,
                }}
              />
              <button
                type="button"
                onClick={() => {
                  void buscarCEP(profile.cep ?? "");
                }}
                disabled={buscandoCep}
                style={{
                  padding: "8px 16px",
                  background: "#f3f4f6",
                  border: "1px solid #d1d5db",
                  borderRadius: 8,
                  fontSize: 13,
                  cursor: "pointer",
                }}
              >
                {buscandoCep ? "..." : "Buscar"}
              </button>
            </div>
            {errors.cep && <p style={{ color: "#dc2626", fontSize: 11, marginTop: 3 }}>{errors.cep}</p>}
          </div>
          {field("Logradouro", "logradouro", { hint: "Preenchido automaticamente pelo CEP" })}
          {grid2([
            field("Número", "numero"),
            field("Complemento", "complemento", { hint: "Apto, sala, etc." }),
          ])}
          {field("Bairro", "bairro")}
          {grid2([
            field("Cidade", "cidade"),
            select("UF", "uf", UFS, "UF"),
          ])}
        </div>
      )}

      {tab === "seguranca" && (
        <div>
          <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 16 }}>Alterar senha</h3>
          {passwordField(
            "Senha atual",
            "senhaAtual",
            senhaAtual,
            setSenhaAtual,
            showSenhas.atual,
            () => setShowSenhas((s) => ({ ...s, atual: !s.atual }))
          )}
          {passwordField(
            "Nova senha",
            "novaSenha",
            novaSenha,
            setNovaSenha,
            showSenhas.nova,
            () => setShowSenhas((s) => ({ ...s, nova: !s.nova })),
            "Mínimo 8 caracteres"
          )}
          {passwordField(
            "Confirmar nova senha",
            "confirmSenha",
            confirmSenha,
            setConfirmSenha,
            showSenhas.confirm,
            () => setShowSenhas((s) => ({ ...s, confirm: !s.confirm }))
          )}
          <button
            type="button"
            onClick={() => {
              void alterarSenha();
            }}
            disabled={saving}
            style={{
              padding: "9px 20px",
              background: "#2563eb",
              color: "white",
              border: "none",
              borderRadius: 8,
              fontSize: 13,
              fontWeight: 600,
              cursor: "pointer",
              opacity: saving ? 0.6 : 1,
            }}
          >
            {saving ? "Alterando..." : "Alterar senha"}
          </button>
        </div>
      )}

      {tab !== "seguranca" && (
        <div style={{ marginTop: 24, display: "flex", justifyContent: "flex-end" }}>
          <button
            type="button"
            onClick={() => {
              void salvar();
            }}
            disabled={saving}
            style={{
              padding: "9px 24px",
              background: "#2563eb",
              color: "white",
              border: "none",
              borderRadius: 8,
              fontSize: 14,
              fontWeight: 600,
              cursor: "pointer",
              opacity: saving ? 0.6 : 1,
            }}
          >
            {saving ? "Salvando..." : "Salvar alterações"}
          </button>
        </div>
      )}
    </div>
  );
}
