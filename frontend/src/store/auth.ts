import { create } from 'zustand';
import Cookies from 'js-cookie';
import type { User } from '@/types';
import { auth } from '@/lib/api';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string, tenantId: string) => Promise<void>;
  logout: () => void;
  setUser: (user: User) => void;
  clearError: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,

  login: async (email, password, tenantId) => {
    set({ isLoading: true, error: null });
    try {
      const data = await auth.login(email, password, tenantId);
      Cookies.set('access_token', data.access_token, { expires: 15 / 1440 });
      Cookies.set('refresh_token', data.refresh_token, { expires: 7 });
      Cookies.set('user', JSON.stringify(data.user), { expires: 7 });
      set({ user: data.user, isAuthenticated: true, isLoading: false });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Login failed';
      set({ error: message, isLoading: false });
      throw err;
    }
  },

  logout: () => {
    auth.logout();
    set({ user: null, isAuthenticated: false, isLoading: false });
  },

  setUser: (user) => set({ user, isAuthenticated: true, isLoading: false }),

  clearError: () => set({ error: null }),
}));
