import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL ?? "/api/v1";

export const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

const ALLOWED_PARENT_ORIGINS = [
  "http://localhost:5173",
  "http://127.0.0.1:5173",
  "http://localhost:5174",
  "http://127.0.0.1:5174",
];

function applyToken(token: string) {
  localStorage.setItem("access_token", token);
  window.dispatchEvent(new CustomEvent("token-ready", { detail: { token } }));
}

/** SSO via query (nova aba) — antes do primeiro request. */
export function hydrateTokenFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const sso = params.get("sso_token");
  if (sso) {
    applyToken(sso);
    params.delete("sso_token");
    const qs = params.toString();
    const next = `${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`;
    window.history.replaceState({}, "", next);
  }
}

/** Token enviado pelo NextGen (iframe) via postMessage. */
window.addEventListener("message", (event: MessageEvent) => {
  if (!ALLOWED_PARENT_ORIGINS.includes(event.origin)) return;
  const d = event.data;
  if (d?.type === "AUTH_TOKEN" && typeof d.token === "string") {
    applyToken(d.token);
  }
});

hydrateTokenFromUrl();
