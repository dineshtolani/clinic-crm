'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Calendar, Users, MessageSquare, Clock, CheckCircle } from 'lucide-react';
import Card from '@/components/ui/Card';
import Badge from '@/components/ui/Badge';
import { useAuthStore } from '@/store/auth';
import { appointments, patients } from '@/lib/api';
import type { Appointment, Patient } from '@/types';

export default function DoctorDashboard() {
  const { user } = useAuthStore();
  const [appts, setAppts] = useState<Appointment[]>([]);
  const [patientList, setPatientList] = useState<Patient[]>([]);

  useEffect(() => {
    appointments.list().then(setAppts).catch(() => {});
    patients.list().then(setPatientList).catch(() => {});
  }, []);

  const todayAppts = appts.filter(a => {
    const today = new Date().toISOString().split('T')[0];
    return a.appointment_date.startsWith(today) && a.status !== 'cancelled';
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Dr. {user?.last_name}&apos;s Dashboard
        </h1>
        <p className="text-gray-600">Your clinical overview for today</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-blue-100">
              <Calendar className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{todayAppts.length}</p>
              <p className="text-sm text-gray-500">Today&apos;s Appointments</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-green-100">
              <Users className="h-6 w-6 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{patientList.length}</p>
              <p className="text-sm text-gray-500">Total Patients</p>
            </div>
          </div>
        </Card>
        <Link href="/doctor/chat">
          <Card className="hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-purple-100">
                <MessageSquare className="h-6 w-6 text-purple-600" />
              </div>
              <div>
                <p className="text-lg font-bold text-gray-900">Clinical AI</p>
                <p className="text-sm text-gray-500">Get clinical insights</p>
              </div>
            </div>
          </Card>
        </Link>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-orange-100">
              <CheckCircle className="h-6 w-6 text-orange-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">
                {appts.filter(a => a.status === 'completed').length}
              </p>
              <p className="text-sm text-gray-500">Completed</p>
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Today&apos;s Schedule</h2>
        {todayAppts.length === 0 ? (
          <p className="text-sm text-gray-500">No appointments scheduled for today</p>
        ) : (
          <div className="space-y-3">
            {todayAppts.map(a => (
              <div key={a.id} className="flex items-center justify-between rounded-lg border border-gray-100 p-4">
                <div className="flex items-center gap-4">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 text-sm font-bold text-blue-600">
                    {new Date(a.appointment_date).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-900">{a.patient_name || 'Patient'}</p>
                    <p className="text-xs text-gray-500">{a.type} - {a.reason}</p>
                  </div>
                </div>
                <Badge variant={
                  a.status === 'completed' ? 'success' :
                  a.status === 'in_progress' ? 'warning' : 'info'
                }>
                  {a.status}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
