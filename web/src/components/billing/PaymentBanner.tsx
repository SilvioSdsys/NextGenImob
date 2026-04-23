import { Link } from "react-router-dom";
import type { SubscriptionStatus } from "@/types/billing";

interface PaymentBannerProps {
  status: SubscriptionStatus;
  gracePeriodEnd: string | null;
}

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
}

export function PaymentBanner({ status, gracePeriodEnd }: PaymentBannerProps) {
  const bannerConfig: Partial<
    Record<
      SubscriptionStatus,
      { bg: string; border: string; icon: string; title: string; message: string; cta: string }
    >
  > = {
    past_due: {
      bg: "bg-amber-50",
      border: "border-l-amber-500",
      icon: "⚠️",
      title: "Fatura em aberto",
      message: "Regularize o pagamento para manter o acesso completo.",
      cta: "Ver fatura",
    },
    grace_period: {
      bg: "bg-orange-50",
      border: "border-l-orange-500",
      icon: "🔒",
      title: "Modo leitura ativo",
      message: `Conta em modo leitura por inadimplência. Prazo crítico: ${formatDate(gracePeriodEnd)}.`,
      cta: "Regularizar agora",
    },
    cancelled: {
      bg: "bg-slate-100",
      border: "border-l-slate-500",
      icon: "📋",
      title: "Assinatura cancelada",
      message: "Renove ou entre em contato com o suporte para reativar os serviços.",
      cta: "Ver faturamento",
    },
  };

  const config = bannerConfig[status];
  if (!config) return null;

  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-3 border-l-4 px-4 py-3 ${config.bg} ${config.border} rounded-r-lg`}
      role="alert"
    >
      <div className="flex items-start gap-3 min-w-0">
        <span className="text-xl shrink-0">{config.icon}</span>
        <div className="min-w-0">
          <p className="font-semibold text-sm text-slate-900">{config.title}</p>
          <p className="text-sm text-slate-600">{config.message}</p>
        </div>
      </div>
      <Link
        to="/settings/billing"
        className="shrink-0 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
      >
        {config.cta}
      </Link>
    </div>
  );
}
