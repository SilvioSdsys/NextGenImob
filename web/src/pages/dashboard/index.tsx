import {
  Users,
  TrendingUp,
  Clock,
  Zap,
  ArrowRight,
  ArrowUpRight,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "../../store/auth";
import { Link } from "react-router-dom";
import { usePermission } from "@/hooks/usePermission";
import { api } from "@/lib/api";
import type { BillingSubscriptionResponse } from "@/types/billing";
import { SentimentPanel } from "@/components/analytics/SentimentPanel";
import { AttendanceScoreCard } from "@/components/analytics/AttendanceScoreCard";
import { ForecastCard } from "@/components/analytics/ForecastCard";

const METRICS = [
  {
    label: "Leads Ativos",
    value: "—",
    icon: Users,
    iconBg: "linear-gradient(135deg, #dbeafe, #bfdbfe)",
    iconColor: "#2563eb",
    note: "Analytics — Módulo 5",
  },
  {
    label: "Taxa de Conversão",
    value: "—",
    icon: TrendingUp,
    iconBg: "linear-gradient(135deg, #d1fae5, #a7f3d0)",
    iconColor: "#059669",
    note: "Analytics — Módulo 5",
  },
  {
    label: "Tempo Médio de Resposta",
    value: "—",
    icon: Clock,
    iconBg: "linear-gradient(135deg, #fef3c7, #fde68a)",
    iconColor: "#d97706",
    note: "Analytics — Módulo 5",
  },
  {
    label: "Leads Hoje",
    value: "—",
    icon: Zap,
    iconBg: "linear-gradient(135deg, #ede9fe, #ddd6fe)",
    iconColor: "#7c3aed",
    note: "Analytics — Módulo 5",
  },
];

export function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const accessToken = useAuthStore((s) => s.accessToken);
  const canReadAnalytics = usePermission("analytics:read");

  const { data: subscription } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 120_000,
    enabled: Boolean(accessToken),
    retry: false,
  });
  const hasAnalyticsAi = subscription?.features_enabled?.includes("analytics_ai") ?? false;

  const hour = new Date().getHours();
  const greeting =
    hour < 12 ? "Bom dia" : hour < 18 ? "Boa tarde" : "Boa noite";

  return (
    <div style={{ maxWidth: "1200px", margin: "0 auto" }}>
      <div style={{ marginBottom: "32px" }}>
        <p
          style={{
            fontSize: "13px",
            color: "var(--color-text-muted)",
            marginBottom: "4px",
          }}
        >
          {greeting},{" "}
          <strong style={{ color: "var(--color-text-secondary)" }}>
            {user?.full_name?.split(" ")[0] ?? user?.email?.split("@")[0] ?? "Admin"}
          </strong>{" "}
          👋
        </p>
        <h1
          style={{
            fontFamily: "'Plus Jakarta Sans', sans-serif",
            fontSize: "26px",
            fontWeight: 800,
            color: "var(--color-text-primary)",
            lineHeight: 1.2,
            margin: 0,
          }}
        >
          Dashboard
        </h1>
        <p
          style={{
            fontSize: "13px",
            color: "var(--color-text-muted)",
            marginTop: "6px",
          }}
        >
          Visão geral do seu pipeline imobiliário
        </p>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
          gap: "16px",
          marginBottom: "24px",
        }}
      >
        {METRICS.map(({ label, value, icon: Icon, iconBg, iconColor, note }) => (
          <div
            key={label}
            style={{
              background: "var(--color-surface)",
              borderRadius: "var(--radius-lg)",
              border: "1px solid var(--color-border)",
              padding: "20px",
              boxShadow: "var(--shadow-sm)",
              transition: "box-shadow 0.2s ease, transform 0.2s ease",
              cursor: "default",
            }}
            onMouseOver={(e) => {
              e.currentTarget.style.boxShadow = "var(--shadow-md)";
              e.currentTarget.style.transform = "translateY(-1px)";
            }}
            onMouseOut={(e) => {
              e.currentTarget.style.boxShadow = "var(--shadow-sm)";
              e.currentTarget.style.transform = "translateY(0)";
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "flex-start",
                justifyContent: "space-between",
                marginBottom: "16px",
              }}
            >
              <p
                style={{
                  fontSize: "13px",
                  fontWeight: 500,
                  color: "var(--color-text-secondary)",
                  margin: 0,
                }}
              >
                {label}
              </p>
              <div
                style={{
                  width: "36px",
                  height: "36px",
                  background: iconBg,
                  borderRadius: "10px",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  flexShrink: 0,
                }}
              >
                <Icon size={18} color={iconColor} />
              </div>
            </div>

            <div
              style={{
                fontFamily: "'Plus Jakarta Sans', sans-serif",
                fontSize: "28px",
                fontWeight: 800,
                color: "var(--color-text-primary)",
                lineHeight: 1,
                marginBottom: "8px",
              }}
            >
              {value}
            </div>

            <p
              style={{
                fontSize: "11px",
                color: "var(--color-text-muted)",
                margin: 0,
                display: "flex",
                alignItems: "center",
                gap: "4px",
              }}
            >
              <ArrowUpRight size={12} />
              {note}
            </p>
          </div>
        ))}
      </div>

      {hasAnalyticsAi && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
            gap: "16px",
            marginBottom: "24px",
          }}
        >
          {canReadAnalytics && (
            <>
              <SentimentPanel period="30d" />
              <ForecastCard period="30d" />
            </>
          )}
          {user?.user_id != null && user.user_id > 0 && (
            <AttendanceScoreCard userId={user.user_id} />
          )}
        </div>
      )}

      <div
        style={{
          background: "linear-gradient(135deg, #1e3a5f 0%, #1d4ed8 100%)",
          borderRadius: "var(--radius-lg)",
          padding: "28px 32px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "24px",
          boxShadow: "0 8px 32px rgba(29, 78, 216, 0.25)",
        }}
      >
        <div>
          <h2
            style={{
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontSize: "18px",
              fontWeight: 700,
              color: "white",
              margin: "0 0 6px",
            }}
          >
            Pipeline de Leads
          </h2>
          <p
            style={{
              fontSize: "13px",
              color: "rgba(255,255,255,0.7)",
              margin: 0,
            }}
          >
            Gerencie leads no Kanban — arraste entre stages e acompanhe o funil
            em tempo real.
          </p>
        </div>
        <Link
          to="/leads"
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            background: "white",
            color: "#1d4ed8",
            fontSize: "13px",
            fontWeight: 700,
            padding: "10px 20px",
            borderRadius: "8px",
            textDecoration: "none",
            whiteSpace: "nowrap",
            boxShadow: "0 2px 8px rgba(0,0,0,0.15)",
            transition: "all 0.15s ease",
            flexShrink: 0,
          }}
          onMouseOver={(e) =>
            (e.currentTarget.style.transform = "translateX(2px)")
          }
          onMouseOut={(e) =>
            (e.currentTarget.style.transform = "translateX(0)")
          }
        >
          Ir para Leads
          <ArrowRight size={15} />
        </Link>
      </div>
    </div>
  );
}
