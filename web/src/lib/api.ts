import axios, { type InternalAxiosRequestConfig } from "axios";
import { useAuthStore } from "../store/auth";

const baseURL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  "http://localhost:8000/api/v1";

const gamConversaoBaseURL =
  (import.meta.env.VITE_GAMCONVERSAO_URL as string | undefined) ??
  "http://localhost:8001/api/v1";

const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

/** Chamadas públicas (portal cliente, upload por token) — sem JWT. */
export const publicApi = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
});

// Instância para autenticação (GamConversao Mock)
export const authApi = axios.create({
  baseURL: gamConversaoBaseURL,
  headers: { "Content-Type": "application/json" },
});

/** JWT do GamConversao (login) — usado em /users, /users/me, etc. */
authApi.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const logout = useAuthStore.getState().logout;
      logout();
      sessionStorage.setItem(
        "login_message",
        "Sessão inválida ou expirada. Para usar o mock de login: configure GAMCONVERSAO_PUBLIC_KEY no backend/.env com a chave de http://localhost:8001/api/v1/public-key"
      );
      window.location.href = "/login";
    }

    return Promise.reject(error);
  }
);

export { api };
export default api;

