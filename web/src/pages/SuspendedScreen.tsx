import { Link } from "react-router-dom";
import { useAuthStore } from "@/store/auth";

/** Bloqueio total do layout quando a assinatura do tenant está suspensa. */
export function SuspendedScreen() {
  const email = useAuthStore((s) => s.user?.email);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="max-w-md space-y-6 p-8 text-center">
        <div className="text-6xl" aria-hidden>
          🔒
        </div>
        <h1 className="text-2xl font-bold text-slate-900">Conta suspensa</h1>
        <p className="text-slate-600">
          O acesso à plataforma foi suspenso por inadimplência. Seus dados estão preservados e serão restaurados após a
          regularização do pagamento.
        </p>
        <Link
          to="/settings/billing"
          className="block rounded-md bg-slate-900 px-4 py-3 text-center text-sm font-semibold text-white hover:bg-slate-800"
        >
          Regularizar pagamento
        </Link>
        <p className="text-sm text-slate-400">
          Precisa de ajuda?{" "}
          <a href="mailto:suporte@nextgenimob.com.br" className="text-slate-600 underline">
            suporte@nextgenimob.com.br
          </a>
        </p>
        {email && (
          <p className="text-xs text-slate-500">
            Sessão: <strong>{email}</strong>
          </p>
        )}
      </div>
    </div>
  );
}
