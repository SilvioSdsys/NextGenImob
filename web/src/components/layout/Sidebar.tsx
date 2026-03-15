import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  Building2,
  ChevronRight,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/leads", label: "Pipeline", icon: Users },
];

export function Sidebar() {
  return (
    <aside
      style={{
        width: "224px",
        background: "var(--sidebar-bg)",
        borderRight: "1px solid var(--sidebar-border)",
        display: "flex",
        flexDirection: "column",
        flexShrink: 0,
      }}
    >
      <div
        style={{
          height: "64px",
          display: "flex",
          alignItems: "center",
          padding: "0 20px",
          borderBottom: "1px solid var(--sidebar-border)",
          gap: "10px",
        }}
      >
        <div
          style={{
            width: "32px",
            height: "32px",
            background: "linear-gradient(135deg, #3b82f6, #1d4ed8)",
            borderRadius: "8px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexShrink: 0,
          }}
        >
          <Building2 size={16} color="white" />
        </div>
        <div>
          <div
            style={{
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontWeight: 700,
              fontSize: "14px",
              color: "white",
              lineHeight: 1.2,
            }}
          >
            NextGen
          </div>
          <div
            style={{
              fontSize: "11px",
              color: "var(--sidebar-text)",
              lineHeight: 1.2,
            }}
          >
            Imob
          </div>
        </div>
      </div>

      <div style={{ flex: 1, padding: "12px 10px", overflowY: "auto" }}>
        <p
          style={{
            fontSize: "10px",
            fontWeight: 600,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "var(--sidebar-text)",
            padding: "4px 10px 8px",
          }}
        >
          Menu
        </p>

        <nav style={{ display: "flex", flexDirection: "column", gap: "2px" }}>
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                gap: "10px",
                padding: "8px 10px",
                borderRadius: "8px",
                fontSize: "13.5px",
                fontWeight: isActive ? 600 : 500,
                textDecoration: "none",
                transition: "all 0.15s ease",
                background: isActive ? "var(--sidebar-active-bg)" : "transparent",
                color: isActive ? "var(--sidebar-active-text)" : "var(--sidebar-text)",
              })}
            >
              {({ isActive }) => (
                <>
                  <Icon size={16} />
                  <span style={{ flex: 1 }}>{label}</span>
                  {isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      <div
        style={{
          padding: "12px 20px",
          borderTop: "1px solid var(--sidebar-border)",
        }}
      >
        <div
          style={{
            fontSize: "11px",
            color: "var(--sidebar-text)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <span>MVP v1.0</span>
          <span
            style={{
              background: "rgba(16,185,129,0.15)",
              color: "#34d399",
              fontSize: "10px",
              fontWeight: 600,
              padding: "1px 6px",
              borderRadius: "4px",
            }}
          >
            LIVE
          </span>
        </div>
      </div>
    </aside>
  );
}
