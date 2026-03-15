import { create } from "zustand";
import { setRefreshToken, removeRefreshToken } from "../lib/secureStorage";

export interface AuthUser {
  email: string;
  user_id: number;
  tenant_id: number;
  permissions: string[];
}

interface AuthState {
  accessToken: string | null;
  user: AuthUser | null;
  permissions: string[];
  login: (accessToken: string, refreshToken: string, user: AuthUser) => Promise<void>;
  logout: () => Promise<void>;
  setTokens: (accessToken: string, user: AuthUser) => void;
  hasPermission: (permission: string) => boolean;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,
  user: null,
  permissions: [],

  login: async (accessToken, refreshToken, user) => {
    await setRefreshToken(refreshToken);
    set({
      accessToken,
      user,
      permissions: user.permissions ?? [],
    });
  },

  logout: async () => {
    await removeRefreshToken();
    set({
      accessToken: null,
      user: null,
      permissions: [],
    });
  },

  setTokens: (accessToken, user) => {
    set({
      accessToken,
      user,
      permissions: user?.permissions ?? [],
    });
  },

  hasPermission: (permission: string) => {
    const { permissions } = get();
    return permissions.includes(permission);
  },
}));
