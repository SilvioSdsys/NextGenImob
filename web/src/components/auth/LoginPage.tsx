import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Building2, Eye, EyeOff } from "lucide-react";
import { useAuthStore } from "../../store/auth";
import { authApi } from "@/lib/api";

interface LoginResponse {
  access_token: string;
  user?: {
    id?: number;
    email: string;
    user_id?: number;
    tenant_id: number;
    permissions?: string[];
    full_name?: string;
    roles?: string[];
  };
}

const inputStyle: React.CSSProperties = {
  width: "100%",
  padding: "10px 14px",
  borderRadius: "8px",
  border: "1px solid var(--color-border)",
  background: "var(--color-surface)",
  fontSize: "14px",
  color: "var(--color-text-primary)",
  outline: "none",
  transition: "border-color 0.15s ease, box-shadow 0.15s ease",
  boxSizing: "border-box",
};

const labelStyle: React.CSSProperties = {
  display: "block",
  fontSize: "13px",
  fontWeight: 600,
  color: "var(--color-text-secondary)",
  marginBottom: "6px",
};

const LOGIN_MESSAGE_KEY = "login_message";

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);

  useEffect(() => {
    const msg = sessionStorage.getItem(LOGIN_MESSAGE_KEY);
    if (msg) {
      sessionStorage.removeItem(LOGIN_MESSAGE_KEY);
      setInfoMessage(msg);
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { data } = await authApi.post<LoginResponse>("/auth/login", {
        email,
        password,
      });
      const token = data.access_token;
      const user = data.user ?? {
        email: email,
        user_id: 0,
        tenant_id: 0,
        permissions: [] as string[],
      };
      login(token, {
        email: user.email,
        user_id: user.user_id ?? user.id ?? 0,
        tenant_id: user.tenant_id,
        permissions: user.permissions ?? [],
        full_name: user.full_name,
        roles: user.roles,
      });
      navigate("/dashboard", { replace: true });
    } catch (err: unknown) {
      const detail =
        (err as any)?.response?.data?.detail ??
        (err as any)?.response?.data?.error ??
        (err as any)?.response?.data?.message ??
        "Email ou senha inválidos";
      setError(typeof detail === "string" ? detail : "Email ou senha inválidos");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        background: "var(--color-surface-2)",
      }}
    >
      {/* Painel esquerdo — branding */}
      <div
        style={{
          width: "420px",
          background:
            "linear-gradient(160deg, #0f172a 0%, #1e3a5f 60%, #1d4ed8 100%)",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "48px 40px",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          <div
            style={{
              width: "40px",
              height: "40px",
              background: "rgba(255,255,255,0.15)",
              backdropFilter: "blur(8px)",
              borderRadius: "10px",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              border: "1px solid rgba(255,255,255,0.2)",
            }}
          >
            <Building2 size={20} color="white" />
          </div>
          <div>
            <div
              style={{
                fontFamily: "'Plus Jakarta Sans', sans-serif",
                fontWeight: 800,
                fontSize: "18px",
                color: "white",
              }}
            >
              NextGen Imob
            </div>
            <div
              style={{
                fontSize: "12px",
                color: "rgba(255,255,255,0.5)",
              }}
            >
              CRM Imobiliário
            </div>
          </div>
        </div>

        <div>
          <h1
            style={{
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontSize: "32px",
              fontWeight: 800,
              color: "white",
              lineHeight: 1.25,
              margin: "0 0 16px",
            }}
          >
            Transforme leads em vendas com inteligência
          </h1>
          <p
            style={{
              fontSize: "14px",
              color: "rgba(255,255,255,0.6)",
              lineHeight: 1.7,
              margin: 0,
            }}
          >
            Pipeline completo, roleta automática, espelho de vendas e analytics
            em tempo real para sua equipe comercial.
          </p>
        </div>

        <div style={{ display: "flex", gap: "24px" }}>
          {[
            { value: "98%", label: "Uptime SLA" },
            { value: "<2s", label: "Resposta" },
            { value: "Multi", label: "Tenant" },
          ].map(({ value, label }) => (
            <div key={label}>
              <div
                style={{
                  fontFamily: "'Plus Jakarta Sans', sans-serif",
                  fontSize: "22px",
                  fontWeight: 800,
                  color: "white",
                }}
              >
                {value}
              </div>
              <div
                style={{
                  fontSize: "12px",
                  color: "rgba(255,255,255,0.5)",
                }}
              >
                {label}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Painel direito — formulário */}
      <div
        style={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "40px 24px",
        }}
      >
        <div style={{ width: "100%", maxWidth: "400px" }}>
          <div style={{ marginBottom: "32px" }}>
            <h2
              style={{
                fontFamily: "'Plus Jakarta Sans', sans-serif",
                fontSize: "24px",
                fontWeight: 800,
                color: "var(--color-text-primary)",
                margin: "0 0 8px",
              }}
            >
              Entrar na conta
            </h2>
            <p
              style={{
                fontSize: "13px",
                color: "var(--color-text-muted)",
                margin: 0,
              }}
            >
              Use suas credenciais de acesso ao sistema
            </p>
          </div>

          <form onSubmit={handleSubmit}>
            {infoMessage && (
              <div
                role="status"
                style={{
                  background: "#eff6ff",
                  border: "1px solid #bfdbfe",
                  borderRadius: "8px",
                  padding: "10px 14px",
                  fontSize: "13px",
                  color: "#1e40af",
                  marginBottom: "16px",
                }}
              >
                {infoMessage}
              </div>
            )}
            {error && (
              <div
                role="alert"
                style={{
                  background: "#fef2f2",
                  border: "1px solid #fecaca",
                  borderRadius: "8px",
                  padding: "10px 14px",
                  fontSize: "13px",
                  color: "#b91c1c",
                  marginBottom: "16px",
                }}
              >
                {error}
              </div>
            )}

            <div style={{ marginBottom: "16px" }}>
              <label htmlFor="email" style={labelStyle}>
                Email
              </label>
              <input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                style={inputStyle}
                onFocus={(e) => {
                  e.target.style.borderColor = "var(--color-primary-500)";
                  e.target.style.boxShadow =
                    "0 0 0 3px rgba(59,130,246,0.1)";
                }}
                onBlur={(e) => {
                  e.target.style.borderColor = "var(--color-border)";
                  e.target.style.boxShadow = "none";
                }}
              />
            </div>

            <div style={{ marginBottom: "20px" }}>
              <label htmlFor="password" style={labelStyle}>
                Senha
              </label>
              <div style={{ position: "relative" }}>
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  style={{ ...inputStyle, paddingRight: "40px" }}
                  onFocus={(e) => {
                    e.target.style.borderColor = "var(--color-primary-500)";
                    e.target.style.boxShadow =
                      "0 0 0 3px rgba(59,130,246,0.1)";
                  }}
                  onBlur={(e) => {
                    e.target.style.borderColor = "var(--color-border)";
                    e.target.style.boxShadow = "none";
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((p) => !p)}
                  tabIndex={-1}
                  aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                  style={{
                    position: "absolute",
                    right: "10px",
                    top: "50%",
                    transform: "translateY(-50%)",
                    background: "none",
                    border: "none",
                    color: "#9ca3af",
                    cursor: "pointer",
                    padding: "4px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              style={{
                width: "100%",
                padding: "11px",
                borderRadius: "8px",
                background: "linear-gradient(135deg, #2563eb, #1d4ed8)",
                color: "white",
                fontWeight: 700,
                fontSize: "14px",
                border: "none",
                cursor: loading ? "not-allowed" : "pointer",
                boxShadow: "0 4px 12px rgba(37,99,235,0.3)",
                transition: "all 0.15s ease",
                opacity: loading ? 0.8 : 1,
              }}
            >
              {loading ? "Entrando…" : "Entrar"}
            </button>
          </form>

          <p
            style={{
              fontSize: "12px",
              color: "var(--color-text-muted)",
              textAlign: "center",
              marginTop: "24px",
            }}
          >
            Acesso protegido por JWT + MFA • GamConversao v3.0
          </p>
        </div>
      </div>
    </div>
  );
}
