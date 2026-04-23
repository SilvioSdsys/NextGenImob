import { NavLink } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  LayoutDashboard,
  Users,
  Building2,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  LayoutGrid,
  CalendarDays,
  CheckSquare,
  Upload,
  FileText,
  CreditCard,
  ShieldCheck,
  Brain,
  Link2,
  Landmark,
  Shield,
} from "lucide-react";
import { usePermission, useRole } from "@/hooks/usePermission";
import { useAuthStore } from "@/store/auth";
import { api } from "@/lib/api";
import type { BillingSubscriptionResponse } from "@/types/billing";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/leads", label: "Funil", icon: Users },
  { to: "/agenda", label: "Agenda", icon: CalendarDays },
  { to: "/propostas", label: "Propostas", icon: FileText },
  { to: "/inventory", label: "Inventário", icon: LayoutGrid },
];

export function Sidebar() {
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    return localStorage.getItem("sidebar_collapsed") === "true";
  });

  function toggleCollapsed() {
    setCollapsed((prev) => {
      localStorage.setItem("sidebar_collapsed", String(!prev));
      return !prev;
    });
  }

  const accessToken = useAuthStore((s) => s.accessToken);
  const canApproveProposals = usePermission("proposals:approve");
  const canManageInventory = usePermission("inventory:manage_price");
  const canReadContracts = usePermission("contracts:read");
  const canReadBilling = usePermission("billing:read");
  const canManageBilling = usePermission("billing:manage");
  const canReadLeads = usePermission("leads:read");
  const canReadAnalytics = usePermission("analytics:read");
  const isSuperAdmin = useRole("super_admin");
  const isGamAdmin = useRole("admin") || isSuperAdmin;

  const { data: subscription } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 120_000,
    enabled: Boolean(accessToken),
    retry: false,
  });
  const showAiModel = canReadLeads && (subscription?.features_enabled?.includes("analytics_ai") ?? false);

  return (
    <aside
      style={{
        width: collapsed ? "64px" : "230px",
        background: "var(--sidebar-bg)",
        borderRight: "1px solid var(--sidebar-border)",
        display: "flex",
        flexDirection: "column",
        flexShrink: 0,
        overflow: "hidden",
        transition: "width 200ms ease",
      }}
    >
      <div
        style={{
          height: "64px",
          display: "flex",
          alignItems: "center",
          justifyContent: collapsed ? "center" : "space-between",
          padding: collapsed ? "0 8px" : "0 10px 0 20px",
          borderBottom: "1px solid var(--sidebar-border)",
          gap: "10px",
        }}
      >
        {!collapsed && (
          <div style={{ display: "flex", alignItems: "center", gap: "10px", minWidth: 0 }}>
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
        )}
        <button
          type="button"
          onClick={toggleCollapsed}
          title={collapsed ? "Expandir menu" : "Recolher menu"}
          style={{
            border: "none",
            background: "rgba(255,255,255,0.08)",
            color: "rgba(255,255,255,0.9)",
            cursor: "pointer",
            padding: "6px",
            borderRadius: "6px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transition: "background 0.15s ease, color 0.15s ease",
            flexShrink: 0,
          }}
          onMouseEnter={(e) => {
            (e.currentTarget.style.background as any) = "rgba(255,255,255,0.14)";
            (e.currentTarget.style.color as any) = "white";
          }}
          onMouseLeave={(e) => {
            (e.currentTarget.style.background as any) = "rgba(255,255,255,0.08)";
            (e.currentTarget.style.color as any) = "rgba(255,255,255,0.9)";
          }}
        >
          {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
        </button>
      </div>

      <div style={{ flex: 1, padding: "12px 10px", overflowY: "auto" }}>
        {!collapsed && (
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
        )}

        <nav style={{ display: "flex", flexDirection: "column", gap: "2px" }}>
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              title={collapsed ? label : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  {!collapsed && <span style={{ flex: 1 }}>{label}</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          ))}

          {/* Contratos — visível para gerente/admin via contracts:read */}
          {canReadContracts && (
            <NavLink
              to="/proposals/approval"
              title={collapsed ? "Contratos" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
                borderRadius: "8px",
                fontSize: "13.5px",
                fontWeight: isActive ? 600 : 500,
                textDecoration: "none",
                transition: "all 0.15s ease",
                background: isActive
                  ? "var(--sidebar-active-bg)"
                  : "transparent",
                color: isActive
                  ? "var(--sidebar-active-text)"
                  : "var(--sidebar-text)",
              })}
            >
              {({ isActive }) => (
                <>
                  <FileText size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Contratos</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {/* Aprovações — apenas gerente e admin */}
          {canApproveProposals && (
            <NavLink
              to="/proposals/approval"
              title={collapsed ? "Aprovações" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <CheckSquare size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Aprovações</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {showAiModel && (
            <NavLink
              to="/settings/ai-model"
              title={collapsed ? "Modelo IA" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <Brain size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Modelo IA</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {canManageBilling && (
            <NavLink
              to="/settings/lgpd"
              title={collapsed ? "Privacidade (LGPD)" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <Shield size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Privacidade (LGPD)</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {canManageBilling && (
            <NavLink
              to="/settings/erp"
              title={collapsed ? "Integrações ERP" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <Link2 size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Integrações ERP</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {canReadAnalytics && (
            <NavLink
              to="/pos-venda/financiamento"
              title={collapsed ? "Financiamento" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <Landmark size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Financiamento</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {canReadBilling && (
            <NavLink
              to="/settings/billing"
              title={collapsed ? "Faturamento" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <CreditCard size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Faturamento</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {isGamAdmin && (
            <NavLink
              to="/admin"
              title={collapsed ? "Administração" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <ShieldCheck size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Administração</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {isSuperAdmin && (
            <NavLink
              to="/super-admin"
              title={collapsed ? "Super Admin" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <ShieldCheck size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Super Admin</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}

          {/* Importação de Tabela de Preços — apenas admin/gestor com inventory:manage_price */}
          {canManageInventory && (
            <NavLink
              to="/inventory/import"
              title={collapsed ? "Importar Tabela" : undefined}
              style={({ isActive }) => ({
                display: "flex",
                alignItems: "center",
                justifyContent: collapsed ? "center" : "flex-start",
                gap: collapsed ? "0px" : "10px",
                padding: collapsed ? "10px 8px" : "8px 10px",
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
                  <Upload size={16} />
                  {!collapsed && <span style={{ flex: 1 }}>Importar Tabela</span>}
                  {!collapsed && isActive && <ChevronRight size={14} style={{ opacity: 0.6 }} />}
                </>
              )}
            </NavLink>
          )}
        </nav>
      </div>

      <div
        style={{
          padding: collapsed ? "8px 10px" : "12px 20px",
          borderTop: "1px solid var(--sidebar-border)",
        }}
      >
        {!collapsed && (
          <div
            style={{
              fontSize: "11px",
              color: "var(--sidebar-text)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginBottom: 8,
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
        )}

      </div>
    </aside>
  );
}
