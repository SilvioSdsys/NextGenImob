import { Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { api } from "@/lib/api";
import type { TenantBillingStatusResponse } from "@/types/billing";
import { SuspendedScreen } from "@/pages/SuspendedScreen";
import { PaymentBanner } from "@/components/billing/PaymentBanner";
import { useAuthStore } from "@/store/auth";

export function AppLayout() {
  const accessToken = useAuthStore((s) => s.accessToken);

  const { data: billingLayout } = useQuery({
    queryKey: ["billing", "tenant-billing-status"],
    queryFn: () => api.get<TenantBillingStatusResponse>("/billing/tenant-billing-status").then((r) => r.data),
    staleTime: 60_000,
    enabled: Boolean(accessToken),
    retry: false,
  });

  if (billingLayout?.status === "suspended") {
    return <SuspendedScreen />;
  }

  /** Suspended já retornou acima; aqui só restam estados com banner (past_due, grace, cancelled, …). */
  const showGlobalBanner =
    billingLayout && billingLayout.status !== "active" && billingLayout.show_payment_banner;

  return (
    <div
      style={{
        display: "flex",
        height: "100vh",
        overflow: "hidden",
        background: "var(--color-surface-2)",
      }}
    >
      <Sidebar />
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          flex: 1,
          minWidth: 0,
          overflow: "hidden",
        }}
      >
        <TopBar />
        {showGlobalBanner && (
          <div style={{ padding: "12px 32px 0", flexShrink: 0 }}>
            <PaymentBanner
              status={billingLayout.status}
              gracePeriodEnd={billingLayout.grace_period_end}
            />
          </div>
        )}
        <main
          style={{
            flex: 1,
            overflowY: "auto",
            padding: "32px",
          }}
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
