'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Cookies from 'js-cookie';
import type { User } from '@/types';

const roleRedirects: Record<string, string> = {
  patient: '/patient',
  doctor: '/doctor',
  nurse: '/doctor',
  admin: '/admin',
  clinic_admin: '/admin',
  pharmacy: '/pharmacy',
};

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    const userStr = Cookies.get('user');
    if (userStr) {
      try {
        const user: User = JSON.parse(userStr);
        router.push(roleRedirects[user.role] || '/patient');
      } catch {
        router.push('/login');
      }
    } else {
      router.push('/login');
    }
  }, [router]);

  return (
    <div className="flex min-h-screen items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
    </div>
  );
}
