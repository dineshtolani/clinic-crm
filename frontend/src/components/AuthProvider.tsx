'use client';

import { useEffect } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import Cookies from 'js-cookie';
import { useAuthStore } from '@/store/auth';
import type { User } from '@/types';

const publicPaths = ['/login'];

export default function AuthProvider({ children }: { children: React.ReactNode }) {
  const { setUser, logout } = useAuthStore();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const token = Cookies.get('access_token');
    const userStr = Cookies.get('user');

    if (token && userStr) {
      try {
        const user: User = JSON.parse(userStr);
        setUser(user);
      } catch {
        logout();
        if (!publicPaths.includes(pathname)) router.push('/login');
      }
    } else if (!publicPaths.includes(pathname)) {
      router.push('/login');
    }
  }, [pathname, router, setUser, logout]);

  return <>{children}</>;
}
