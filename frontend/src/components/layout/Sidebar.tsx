'use client';

import { usePathname } from 'next/navigation';
import Link from 'next/link';
import {
  LayoutDashboard, Calendar, Pill, Users, Bell,
  Shield, MessageSquare, Activity, Package, ClipboardList,
  Heart, FileText, AlertTriangle,
} from 'lucide-react';
import Avatar from '@/components/ui/Avatar';
import { getRoleColor } from '@/lib/utils';
import type { UserRole } from '@/types';

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
  roles: UserRole[];
}

const navItems: NavItem[] = [
  { label: 'Dashboard', href: '/patient', icon: LayoutDashboard, roles: ['patient'] },
  { label: 'Appointments', href: '/patient/appointments', icon: Calendar, roles: ['patient'] },
  { label: 'Prescriptions', href: '/patient/prescriptions', icon: Pill, roles: ['patient'] },
  { label: 'My Data', href: '/access-log', icon: Shield, roles: ['patient'] },
  { label: 'AI Assistant', href: '/patient/chat', icon: MessageSquare, roles: ['patient'] },

  { label: 'Dashboard', href: '/doctor', icon: LayoutDashboard, roles: ['doctor'] },
  { label: 'Appointments', href: '/doctor/appointments', icon: Calendar, roles: ['doctor'] },
  { label: 'Patients', href: '/doctor/patients', icon: Users, roles: ['doctor'] },
  { label: 'Clinical AI', href: '/doctor/chat', icon: MessageSquare, roles: ['doctor'] },

  { label: 'Dashboard', href: '/admin', icon: LayoutDashboard, roles: ['admin', 'clinic_admin'] },
  { label: 'Users', href: '/admin/users', icon: Users, roles: ['admin', 'clinic_admin'] },
  { label: 'Patients', href: '/admin/patients', icon: Heart, roles: ['admin', 'clinic_admin'] },
  { label: 'Appointments', href: '/admin/appointments', icon: Calendar, roles: ['admin', 'clinic_admin'] },
  { label: 'Audit Log', href: '/admin/audit', icon: FileText, roles: ['admin', 'clinic_admin'] },
  { label: 'Break Glass', href: '/admin/break-glass', icon: AlertTriangle, roles: ['admin', 'clinic_admin'] },

  { label: 'Dashboard', href: '/pharmacy', icon: LayoutDashboard, roles: ['pharmacy'] },
  { label: 'Medicines', href: '/pharmacy/medicines', icon: Package, roles: ['pharmacy'] },
  { label: 'Prescriptions', href: '/pharmacy/prescriptions', icon: ClipboardList, roles: ['pharmacy'] },
  { label: 'Inventory AI', href: '/pharmacy/chat', icon: MessageSquare, roles: ['pharmacy'] },
];

interface SidebarProps {
  user: { role: UserRole; first_name: string; last_name: string; email: string } | null;
  collapsed?: boolean;
}

export default function Sidebar({ user, collapsed = false }: SidebarProps) {
  const pathname = usePathname();
  const role = user?.role || 'patient';
  const filtered = navItems.filter(item => item.roles.includes(role));

  return (
    <aside className={`fixed left-0 top-0 z-40 h-screen border-r border-gray-200 bg-white transition-all ${collapsed ? 'w-16' : 'w-64'}`}>
      <div className="flex h-16 items-center gap-2 border-b border-gray-200 px-4">
        <Activity className="h-6 w-6 text-blue-600 shrink-0" />
        {!collapsed && <span className="font-bold text-gray-900">Clinic CRM</span>}
      </div>

      <nav className="space-y-1 p-3">
        {filtered.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-blue-50 text-blue-700'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              }`}
              title={item.label}
            >
              <Icon className="h-5 w-5 shrink-0" />
              {!collapsed && item.label}
            </Link>
          );
        })}
      </nav>

      {user && !collapsed && (
        <div className="absolute bottom-0 left-0 right-0 border-t border-gray-200 p-4">
          <div className="flex items-center gap-3">
            <Avatar name={`${user.first_name} ${user.last_name}`} size="sm" />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-gray-900 truncate">
                {user.first_name} {user.last_name}
              </p>
              <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${getRoleColor(role)}`}>
                {role.replace('_', ' ')}
              </span>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
