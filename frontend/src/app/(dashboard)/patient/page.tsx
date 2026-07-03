'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Calendar, Pill, MessageSquare, Shield, Clock, FileText } from 'lucide-react';
import Card from '@/components/ui/Card';
import Badge from '@/components/ui/Badge';
import { useAuthStore } from '@/store/auth';
import { appointments, prescriptions } from '@/lib/api';
import type { Appointment, Prescription } from '@/types';

export default function PatientDashboard() {
  const { user } = useAuthStore();
  const [appts, setAppts] = useState<Appointment[]>([]);
  const [rx, setRx] = useState<Prescription[]>([]);

  useEffect(() => {
    appointments.list().then(setAppts).catch(() => {});
    prescriptions.list().then(setRx).catch(() => {});
  }, []);

  const upcomingAppts = appts.filter(a => ['scheduled', 'confirmed'].includes(a.status));
  const activeRx = rx.filter(p => p.status === 'active');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Welcome back, {user?.first_name}
        </h1>
        <p className="text-gray-600">Here&apos;s your health overview</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-blue-100">
              <Calendar className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{upcomingAppts.length}</p>
              <p className="text-sm text-gray-500">Upcoming Appointments</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-green-100">
              <Pill className="h-6 w-6 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{activeRx.length}</p>
              <p className="text-sm text-gray-500">Active Prescriptions</p>
            </div>
          </div>
        </Card>
        <Link href="/patient/chat">
          <Card className="hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-purple-100">
                <MessageSquare className="h-6 w-6 text-purple-600" />
              </div>
              <div>
                <p className="text-lg font-bold text-gray-900">AI Assistant</p>
                <p className="text-sm text-gray-500">Ask health questions</p>
              </div>
            </div>
          </Card>
        </Link>
        <Link href="/access-log">
          <Card className="hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-orange-100">
                <Shield className="h-6 w-6 text-orange-600" />
              </div>
              <div>
                <p className="text-lg font-bold text-gray-900">My Data</p>
                <p className="text-sm text-gray-500">Who accessed it?</p>
              </div>
            </div>
          </Card>
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Upcoming Appointments</h2>
            <Link href="/patient/appointments" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {upcomingAppts.length === 0 ? (
            <p className="text-sm text-gray-500">No upcoming appointments</p>
          ) : (
            <div className="space-y-3">
              {upcomingAppts.slice(0, 3).map(a => (
                <div key={a.id} className="flex items-center justify-between rounded-lg border border-gray-100 p-3">
                  <div className="flex items-center gap-3">
                    <Clock className="h-4 w-4 text-gray-400" />
                    <div>
                      <p className="text-sm font-medium text-gray-900">{a.type}</p>
                      <p className="text-xs text-gray-500">{a.doctor_name || 'Dr. Assigned'}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-sm text-gray-900">{new Date(a.appointment_date).toLocaleDateString()}</p>
                    <Badge variant={a.status === 'confirmed' ? 'success' : 'info'}>{a.status}</Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Active Prescriptions</h2>
            <Link href="/patient/prescriptions" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {activeRx.length === 0 ? (
            <p className="text-sm text-gray-500">No active prescriptions</p>
          ) : (
            <div className="space-y-3">
              {activeRx.slice(0, 3).map(p => (
                <div key={p.id} className="rounded-lg border border-gray-100 p-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-900">{p.medication_name}</p>
                      <p className="text-xs text-gray-500">{p.dosage} - {p.frequency}</p>
                    </div>
                    <Badge variant="success">Active</Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
