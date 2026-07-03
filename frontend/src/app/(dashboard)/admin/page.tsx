'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Users, Heart, Calendar, FileText, AlertTriangle,
  Activity, TrendingUp, Shield
} from 'lucide-react';
import Card from '@/components/ui/Card';
import { useAuthStore } from '@/store/auth';
import { patients, appointments, accessLog } from '@/lib/api';
import type { Patient, Appointment, AccessLogEntry } from '@/types';

export default function AdminDashboard() {
  const { user } = useAuthStore();
  const [patientList, setPatientList] = useState<Patient[]>([]);
  const [appts, setAppts] = useState<Appointment[]>([]);
  const [logs, setLogs] = useState<AccessLogEntry[]>([]);

  useEffect(() => {
    patients.list().then(setPatientList).catch(() => {});
    appointments.list().then(setAppts).catch(() => {});
    accessLog.list().then(setLogs).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Admin Dashboard</h1>
        <p className="text-gray-600">Clinic operations overview</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-blue-100">
              <Heart className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{patientList.length}</p>
              <p className="text-sm text-gray-500">Total Patients</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-green-100">
              <Calendar className="h-6 w-6 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{appts.length}</p>
              <p className="text-sm text-gray-500">Appointments</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-purple-100">
              <Activity className="h-6 w-6 text-purple-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{logs.length}</p>
              <p className="text-sm text-gray-500">Audit Events</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-orange-100">
              <Shield className="h-6 w-6 text-orange-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">0</p>
              <p className="text-sm text-gray-500">Break Glass Events</p>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Quick Actions</h2>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {[
              { label: 'Manage Users', href: '/admin/users', icon: Users, color: 'blue' },
              { label: 'Patient Records', href: '/admin/patients', icon: Heart, color: 'green' },
              { label: 'Audit Log', href: '/admin/audit', icon: FileText, color: 'purple' },
              { label: 'Break Glass Access', href: '/admin/break-glass', icon: AlertTriangle, color: 'red' },
            ].map(item => (
              <Link key={item.href} href={item.href}
                className="flex items-center gap-3 rounded-lg border border-gray-200 p-4 hover:bg-gray-50 transition-colors"
              >
                <item.icon className={`h-5 w-5 text-${item.color}-600`} />
                <span className="text-sm font-medium text-gray-900">{item.label}</span>
              </Link>
            ))}
          </div>
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Recent Audit Events</h2>
            <Link href="/admin/audit" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {logs.length === 0 ? (
            <p className="text-sm text-gray-500">No audit events yet</p>
          ) : (
            <div className="space-y-2">
              {logs.slice(0, 5).map(log => (
                <div key={log.id} className="flex items-center justify-between rounded-lg border border-gray-100 p-3">
                  <div>
                    <p className="text-sm font-medium text-gray-900">{log.action}</p>
                    <p className="text-xs text-gray-500">{log.resource_type}</p>
                  </div>
                  <p className="text-xs text-gray-400">
                    {new Date(log.created_at).toLocaleTimeString()}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">Recent Patients</h2>
          <Link href="/admin/patients" className="text-sm text-blue-600 hover:text-blue-700">
            View all
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="pb-3 text-left font-medium text-gray-500">Name</th>
                <th className="pb-3 text-left font-medium text-gray-500">Email</th>
                <th className="pb-3 text-left font-medium text-gray-500">Phone</th>
                <th className="pb-3 text-left font-medium text-gray-500">Blood Group</th>
                <th className="pb-3 text-left font-medium text-gray-500">Created</th>
              </tr>
            </thead>
            <tbody>
              {patientList.slice(0, 5).map(p => (
                <tr key={p.id} className="border-b border-gray-50">
                  <td className="py-3 font-medium text-gray-900">{p.first_name} {p.last_name}</td>
                  <td className="py-3 text-gray-600">{p.email}</td>
                  <td className="py-3 text-gray-600">{p.phone}</td>
                  <td className="py-3 text-gray-600">{p.blood_group}</td>
                  <td className="py-3 text-gray-400">{new Date(p.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
