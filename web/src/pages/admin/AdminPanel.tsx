import { useEffect, useRef, useState, useMemo, useCallback } from "react";
import { useAuthStore } from "@/store/auth";

/** Origem do painel web GamConversao (sem /api/v1). */
function getGamWebOrigin(): string {
  const explicit = (import.meta.env.VITE_GAMCONVERSAO_WEB_ORIGIN as string | undefined)?.trim();
  if (explicit) return explicit.replace(/\/$/, "");
  const apiBase = (import.meta.env.VITE_GAMCONVERSAO_URL as string | undefined)?.trim();
  if (apiBase?.includes("/api")) {
    return apiBase.replace(/\/api\/v1\/?$/i, "").replace(/\/$/, "") || "http://localhost:8001";
  }
  return "http://localhost:8001";
}

const GAM_ORIGIN = getGamWebOrigin();

const ADMIN_SECTIONS = [
  { key: "users", label: "Usuários", path: "/users", icon: "👥", permission: "users:read" as const },
  { key: "roles", label: "Papéis", path: "/roles", icon: "🛡️", permission: "roles:read" as const },
  { key: "permissions", label: "Permissões", path: "/permissions", icon: "🔑", permission: "permissions:read" as const },
  { key: "audit", label: "Audit Log", path: "/audit-log", icon: "📋", permission: "audit:read" as const },
  { key: "sessions", label: "Sessões", path: "/sessions/admin", icon: "🖥️", permission: "sessions:read" as const },
  { key: "gam-analytics", label: "Acessos", path: "/analytics", icon: "📊", permission: "audit:read" as const },
  { key: "profile", label: "Meu Perfil", path: "/profile", icon: "👤", permission: null },
] as const;

export default function AdminPanel() {
  const accessToken = useAuthStore((s) => s.accessToken);
  const permissions = useAuthStore((s) => s.user?.permissions ?? []);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const [activeSection, setActiveSection] = useState<string>("users");
  const [iframeReady, setIframeReady] = useState(false);
  const [iframeError, setIframeError] = useState(false);
  const [iframeCacheBust] = useState(() => Date.now().toString());

  const hasPermission = useCallback(
    (p: string) => permissions.includes(p),
    [permissions]
  );

  const visibleSections = useMemo(
    () => ADMIN_SECTIONS.filter((s) => s.permission === null || hasPermission(s.permission)),
    [hasPermission]
  );

  useEffect(() => {
    if (!visibleSections.length) return;
    if (!visibleSections.some((s) => s.key === activeSection)) {
      setActiveSection(visibleSections[0].key);
    }
  }, [visibleSections, activeSection]);

  const currentSection = useMemo(() => {
    const found = visibleSections.find((s) => s.key === activeSection);
    return found ?? visibleSections[0];
  }, [activeSection, visibleSections]);

  const iframeSrc = currentSection
    ? `${GAM_ORIGIN}${currentSection.path}?embedded=true&v=${iframeCacheBust}`
    : `${GAM_ORIGIN}/?embedded=true&v=${iframeCacheBust}`;

  const postToken = useCallback(() => {
    const token = useAuthStore.getState().accessToken;
    if (!token || !iframeRef.current?.contentWindow) return;
    iframeRef.current.contentWindow.postMessage({ type: "AUTH_TOKEN", token }, GAM_ORIGIN);
  }, []);

  const handleIframeLoad = useCallback(() => {
    setIframeReady(true);
    setIframeError(false);
    postToken();
  }, [postToken]);

  useEffect(() => {
    if (!iframeReady) return;
    const t = window.setTimeout(() => postToken(), 300);
    return () => window.clearTimeout(t);
  }, [activeSection, iframeReady, postToken, accessToken]);

  function openGamExternal(path: string) {
    const token = useAuthStore.getState().accessToken;
    if (!token) return;
    const url = `${GAM_ORIGIN}${path}?embedded=true&sso_token=${encodeURIComponent(token)}`;
    window.open(url, "_blank", "noopener,noreferrer");
  }

  if (!visibleSections.length) {
    return (
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        Nenhuma permissão de administração no seu usuário. Contate o administrador do tenant.
      </div>
    );
  }

  return (
    <div
      className="flex overflow-hidden rounded-lg border border-gray-200 bg-white"
      style={{ height: "calc(100vh - 128px)", maxHeight: "calc(100vh - 128px)" }}
    >
      <nav className="flex w-52 flex-shrink-0 flex-col gap-1 overflow-y-auto border-r border-gray-200 bg-gray-50 py-4">
        <div className="px-4 pb-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-gray-400">Administração</p>
          <p className="mt-1 text-[11px] text-gray-500">GamConversao (SSO)</p>
        </div>
        {visibleSections.map((section) => (
          <button
            key={section.key}
            type="button"
            onClick={() => {
              setActiveSection(section.key);
              setIframeReady(false);
            }}
            className={`mx-2 flex items-center gap-3 rounded-lg px-4 py-2.5 text-left text-sm transition-colors ${
              activeSection === section.key
                ? "bg-blue-50 font-medium text-blue-700"
                : "text-gray-600 hover:bg-gray-100"
            }`}
          >
            <span className="text-base leading-none">{section.icon}</span>
            <span>{section.label}</span>
          </button>
        ))}
        <div className="mt-auto border-t border-gray-200 px-3 pt-3">
          <button
            type="button"
            onClick={() => currentSection && openGamExternal(currentSection.path)}
            className="w-full rounded-lg px-2 py-2 text-left text-xs text-gray-500 hover:bg-gray-100"
          >
            Abrir seção em nova aba (fallback SSO)
          </button>
        </div>
      </nav>

      <div className="relative flex-1 overflow-hidden">
        {!iframeReady && !iframeError && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-white">
            <div className="flex flex-col items-center gap-3 text-gray-400">
              <div className="h-8 w-8 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
              <span className="text-sm">Carregando painel…</span>
            </div>
          </div>
        )}

        {iframeError && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-white">
            <div className="flex max-w-sm flex-col items-center gap-3 text-center text-gray-500">
              <span className="text-4xl" aria-hidden>
                ⚠️
              </span>
              <p className="font-medium text-gray-700">Serviço GamConversao indisponível</p>
              <p className="text-sm">
                Confira se o mock/API está em <code className="rounded bg-gray-100 px-1">{GAM_ORIGIN}</code>
              </p>
              <button
                type="button"
                onClick={() => {
                  setIframeError(false);
                  setIframeReady(false);
                }}
                className="mt-2 rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700"
              >
                Tentar novamente
              </button>
            </div>
          </div>
        )}

        <iframe
          ref={iframeRef}
          src={iframeSrc}
          onLoad={handleIframeLoad}
          onError={() => setIframeError(true)}
          className="h-full w-full border-0"
          title={currentSection ? `Administração — ${currentSection.label}` : "Administração"}
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
        />
      </div>
    </div>
  );
}
