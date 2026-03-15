import { create } from "zustand";

export interface AuthUser {
  email: string;
  user_id: number;
  tenant_id: number;
  permissions: string[];
  full_name?: string;
  roles?: string[];
}

interface AuthState {
  accessToken: string | null;
  user: AuthUser | null;
  permissions: string[];
  login: (accessToken: string, user: AuthUser) => void;
  logout: () => void;
  hasPermission: (permission: string) => boolean;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  accessToken: null,
  user: null,
  permissions: [],

  login: (accessToken, user) => {
    set({
      accessToken,
      user,
      permissions: user.permissions ?? [],
    });
  },

  logout: () => {
    set({
      accessToken: null,
      user: null,
      permissions: [],
    });
  },

  hasPermission: (permission: string) => {
    const { permissions } = get();
    return permissions.includes(permission);
  },
}));
