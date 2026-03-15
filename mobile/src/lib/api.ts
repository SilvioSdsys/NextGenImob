import axios, { type InternalAxiosRequestConfig } from "axios";
import { getRefreshToken } from "./secureStorage";
import { useAuthStore } from "../store/auth";

const BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
const REFRESH_URL = `${(process.env.EXPO_PUBLIC_GAMCONVERSAO_URL ?? "http://localhost:8001/api/v1").replace(/\/$/, "")}/auth/refresh`;

export const api = axios.create({
  baseURL: BASE_URL,
  timeout: 10_000,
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

    if (error.response?.status !== 401 || originalRequest._retry) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;
    const refreshToken = await getRefreshToken();

    if (!refreshToken) {
      await useAuthStore.getState().logout();
      return Promise.reject(error);
    }

    try {
      const { data } = await axios.post<{ access_token: string; user?: AuthRefreshUser }>(REFRESH_URL, {
        refresh_token: refreshToken,
      }, { timeout: 10_000 });
      const { setTokens } = useAuthStore.getState();
      setTokens(data.access_token, {
        email: data.user?.email ?? "",
        user_id: data.user?.user_id ?? 0,
        tenant_id: data.user?.tenant_id ?? 0,
        permissions: data.user?.permissions ?? [],
      });
      originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
      return api(originalRequest);
    } catch {
      await useAuthStore.getState().logout();
      return Promise.reject(error);
    }
  }
);

interface AuthRefreshUser {
  email?: string;
  user_id?: number;
  tenant_id?: number;
  permissions?: string[];
}
