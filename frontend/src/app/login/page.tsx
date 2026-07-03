'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Activity, Eye, EyeOff, AlertCircle } from 'lucide-react';
import { useAuthStore } from '@/store/auth';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [tenantId, setTenantId] = useState('00000000-0000-0000-0000-000000000001');
  const [showPassword, setShowPassword] = useState(false);
  const { login, isLoading, error, clearError } = useAuthStore();
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearError();
    try {
      await login(email, password, tenantId);
      router.push('/');
    } catch {
      // error handled by store
    }
  };

  return (
    <div className="flex min-h-screen bg-gray-50">
      <div className="hidden w-1/2 bg-gradient-to-br from-blue-600 to-blue-800 lg:flex lg:flex-col lg:items-center lg:justify-center p-12">
        <div className="text-center text-white">
          <div className="flex items-center justify-center gap-3 mb-8">
            <Activity className="h-12 w-12" />
            <span className="text-4xl font-bold">Clinic CRM</span>
          </div>
          <h1 className="text-3xl font-bold mb-4">HIPAA-Compliant Healthcare Platform</h1>
          <p className="text-blue-200 text-lg max-w-md">
            Secure patient management, AI-powered clinical support, and comprehensive
            compliance controls — all self-hosted with zero data leakage.
          </p>
          <div className="mt-8 grid grid-cols-3 gap-6 text-sm">
            {[
              ['AES-256', 'Encryption'],
              ['6 Roles', 'Access Control'],
              ['AI Gateway', 'Guardrails'],
            ].map(([title, sub]) => (
              <div key={title} className="rounded-lg bg-white/10 px-4 py-3">
                <p className="font-bold">{title}</p>
                <p className="text-blue-200">{sub}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="flex w-full items-center justify-center p-8 lg:w-1/2">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <Activity className="h-8 w-8 text-blue-600" />
            <span className="text-2xl font-bold text-gray-900">Clinic CRM</span>
          </div>

          <h2 className="text-2xl font-bold text-gray-900">Sign in to your account</h2>
          <p className="mt-2 text-sm text-gray-600">
            Enter your credentials to access the healthcare platform
          </p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            {error && (
              <div className="flex items-center gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-700">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {error}
              </div>
            )}

            <Input
              id="email"
              label="Email address"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@clinic.com"
              required
            />

            <div className="relative">
              <Input
                id="password"
                label="Password"
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-9 text-gray-400 hover:text-gray-600"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>

            <Input
              id="tenantId"
              label="Tenant ID"
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
              placeholder="00000000-0000-0000-0000-000000000001"
            />

            <Button type="submit" className="w-full" size="lg" disabled={isLoading}>
              {isLoading ? 'Signing in...' : 'Sign In'}
            </Button>
          </form>

          <div className="mt-8 rounded-lg bg-gray-100 p-4 text-sm text-gray-600">
            <p className="font-medium text-gray-900 mb-2">Demo Accounts:</p>
            <div className="space-y-1 text-xs font-mono">
              <p>Admin: admin@clinic.com / AdminPass123!@#</p>
              <p>Doctor: dr.williams@clinic.com / DoctorPass123!@#</p>
              <p>Patient: john.doe@email.com / PatientPass123!@#</p>
              <p>Pharmacy: pharmacy@clinic.com / PharmacyPass123!@#</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
