import axios, { type InternalAxiosRequestConfig } from "axios";
import { useAuthStore } from "../store/auth";

const baseURL = "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL,
  headers: { "Content-Type": "application/json" },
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
      // Explica o redirect: token rejeitado pelo backend (ex.: chave pública do mock não configurada)
      sessionStorage.setItem(
        "login_message",
        "Sessão inválida ou expirada. Para usar o mock de login: configure GAMCONVERSAO_PUBLIC_KEY no backend/.env com a chave de http://localhost:8001/api/v1/public-key"
      );
      window.location.href = "/login";
    }

    return Promise.reject(error);
  }
);
