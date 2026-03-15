import { useNavigate } from "react-router-dom";
import { LogOut, Bell } from "lucide-react";
import { useAuthStore } from "../../store/auth";

export function TopBar() {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  const initials =
    user?.full_name
      ?.split(" ")
      .map((n: string) => n[0])
      .slice(0, 2)
      .join("")
      .toUpperCase() ?? "U";

  return (
    <header
      style={{
        height: "64px",
        background: "var(--color-surface)",
        borderBottom: "1px solid var(--color-border)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 24px",
        flexShrink: 0,
      }}
    >
      <div style={{ fontSize: "13px", color: "var(--color-text-muted)" }} />

      <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
        <button
          type="button"
          style={{
            width: "36px",
            height: "36px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: "8px",
            border: "1px solid var(--color-border)",
            background: "transparent",
            cursor: "pointer",
            color: "var(--color-text-secondary)",
            transition: "all 0.15s ease",
          }}
          onMouseOver={(e) => {
            e.currentTarget.style.background = "var(--color-surface-3)";
          }}
          onMouseOut={(e) => {
            e.currentTarget.style.background = "transparent";
          }}
          title="Notificações"
        >
          <Bell size={16} />
        </button>

        <div
          style={{
            width: "1px",
            height: "24px",
            background: "var(--color-border)",
          }}
        />

        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <div
            style={{
              width: "34px",
              height: "34px",
              borderRadius: "50%",
              background: "linear-gradient(135deg, #3b82f6, #1d4ed8)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontWeight: 700,
              fontSize: "12px",
              color: "white",
              flexShrink: 0,
            }}
          >
            {initials}
          </div>
          <div>
            <div
              style={{
                fontSize: "13px",
                fontWeight: 600,
                color: "var(--color-text-primary)",
                lineHeight: 1.2,
              }}
            >
              {user?.full_name ?? user?.email ?? "Usuário"}
            </div>
            <div
              style={{
                fontSize: "11px",
                color: "var(--color-text-muted)",
                lineHeight: 1.2,
                textTransform: "capitalize",
              }}
            >
              {user?.roles?.[0] ?? ""}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={handleLogout}
          style={{
            width: "36px",
            height: "36px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            borderRadius: "8px",
            border: "1px solid var(--color-border)",
            background: "transparent",
            cursor: "pointer",
            color: "var(--color-text-secondary)",
            transition: "all 0.15s ease",
          }}
          onMouseOver={(e) => {
            e.currentTarget.style.background = "#fef2f2";
            e.currentTarget.style.borderColor = "#fecaca";
            e.currentTarget.style.color = "#ef4444";
          }}
          onMouseOut={(e) => {
            e.currentTarget.style.background = "transparent";
            e.currentTarget.style.borderColor = "var(--color-border)";
            e.currentTarget.style.color = "var(--color-text-secondary)";
          }}
          title="Sair"
        >
          <LogOut size={15} />
        </button>
      </div>
    </header>
  );
}
