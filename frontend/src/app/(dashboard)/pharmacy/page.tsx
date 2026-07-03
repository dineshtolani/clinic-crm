'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Package, ClipboardList, MessageSquare, AlertTriangle, TrendingDown } from 'lucide-react';
import Card from '@/components/ui/Card';
import Badge from '@/components/ui/Badge';
import { useAuthStore } from '@/store/auth';
import { medicines, prescriptions } from '@/lib/api';
import type { Medicine, Prescription } from '@/types';

export default function PharmacyDashboard() {
  const { user } = useAuthStore();
  const [meds, setMeds] = useState<Medicine[]>([]);
  const [rx, setRx] = useState<Prescription[]>([]);

  useEffect(() => {
    medicines.list().then(setMeds).catch(() => {});
    prescriptions.list().then(setRx).catch(() => {});
  }, []);

  const activeRx = rx.filter(p => p.status === 'active');
  const lowStock = meds.filter(m => m.stock_quantity <= m.reorder_level);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Pharmacy Dashboard</h1>
        <p className="text-gray-600">Medicine inventory and prescription management</p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-blue-100">
              <Package className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{meds.length}</p>
              <p className="text-sm text-gray-500">Total Medicines</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-green-100">
              <ClipboardList className="h-6 w-6 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{activeRx.length}</p>
              <p className="text-sm text-gray-500">Active Prescriptions</p>
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-red-100">
              <AlertTriangle className="h-6 w-6 text-red-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-gray-900">{lowStock.length}</p>
              <p className="text-sm text-gray-500">Low Stock Items</p>
            </div>
          </div>
        </Card>
        <Link href="/pharmacy/chat">
          <Card className="hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-purple-100">
                <MessageSquare className="h-6 w-6 text-purple-600" />
              </div>
              <div>
                <p className="text-lg font-bold text-gray-900">Inventory AI</p>
                <p className="text-sm text-gray-500">Get stock insights</p>
              </div>
            </div>
          </Card>
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Low Stock Alert</h2>
            <Link href="/pharmacy/medicines" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {lowStock.length === 0 ? (
            <p className="text-sm text-gray-500">All medicines are well stocked</p>
          ) : (
            <div className="space-y-3">
              {lowStock.slice(0, 5).map(m => (
                <div key={m.id} className="flex items-center justify-between rounded-lg border border-red-100 bg-red-50 p-3">
                  <div className="flex items-center gap-3">
                    <TrendingDown className="h-4 w-4 text-red-500" />
                    <div>
                      <p className="text-sm font-medium text-gray-900">{m.name}</p>
                      <p className="text-xs text-gray-500">{m.dosage_form} - {m.strength}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-red-600">{m.stock_quantity} left</p>
                    <p className="text-xs text-gray-500">Reorder: {m.reorder_level}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">Recent Prescriptions</h2>
            <Link href="/pharmacy/prescriptions" className="text-sm text-blue-600 hover:text-blue-700">
              View all
            </Link>
          </div>
          {activeRx.length === 0 ? (
            <p className="text-sm text-gray-500">No active prescriptions</p>
          ) : (
            <div className="space-y-3">
              {activeRx.slice(0, 5).map(p => (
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
