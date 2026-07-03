'use client';

import { useEffect, useState } from 'react';
import { Shield, Search, Filter } from 'lucide-react';
import Card from '@/components/ui/Card';
import Badge from '@/components/ui/Badge';
import Input from '@/components/ui/Input';
import { accessLog } from '@/lib/api';
import type { AccessLogEntry } from '@/types';

export default function AccessLogPage() {
  const [logs, setLogs] = useState<AccessLogEntry[]>([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    accessLog.list()
      .then(setLogs)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const filtered = logs.filter(log =>
    !filter ||
    log.action.toLowerCase().includes(filter.toLowerCase()) ||
    log.resource_type.toLowerCase().includes(filter.toLowerCase())
  );

  const getActionColor = (action: string) => {
    if (action.includes('read') || action.includes('view')) return 'info';
    if (action.includes('create') || action.includes('write')) return 'success';
    if (action.includes('delete') || action.includes('break_glass')) return 'danger';
    if (action.includes('update') || action.includes('edit')) return 'warning';
    return 'default';
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-3 mb-2">
          <Shield className="h-6 w-6 text-blue-600" />
          <h1 className="text-2xl font-bold text-gray-900">Who Accessed My Data?</h1>
        </div>
        <p className="text-gray-600">
          Transparency report showing everyone who has accessed your medical records.
          Under HIPAA, you have the right to know who views your health information.
        </p>
      </div>

      <Card>
        <div className="flex items-center gap-4 mb-6">
          <div className="flex-1">
            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
              <input
                type="text"
                placeholder="Search by action or resource type..."
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                className="w-full rounded-lg border border-gray-300 pl-10 pr-4 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-12">
            <div className="h-8 w-8 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="py-12 text-center">
            <Shield className="mx-auto h-12 w-12 text-gray-300 mb-4" />
            <p className="text-gray-500">No access records found</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="pb-3 text-left font-medium text-gray-500">Date & Time</th>
                  <th className="pb-3 text-left font-medium text-gray-500">Action</th>
                  <th className="pb-3 text-left font-medium text-gray-500">Resource</th>
                  <th className="pb-3 text-left font-medium text-gray-500">IP Address</th>
                  <th className="pb-3 text-left font-medium text-gray-500">Details</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map(log => (
                  <tr key={log.id} className="border-b border-gray-50 hover:bg-gray-50">
                    <td className="py-3 text-gray-900">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="py-3">
                      <Badge variant={getActionColor(log.action) as 'info' | 'success' | 'danger' | 'warning' | 'default'}>
                        {log.action}
                      </Badge>
                    </td>
                    <td className="py-3 text-gray-600">{log.resource_type}</td>
                    <td className="py-3 font-mono text-xs text-gray-500">{log.ip_address || 'N/A'}</td>
                    <td className="py-3 text-gray-500 text-xs max-w-xs truncate">
                      {log.user_agent || 'N/A'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card className="bg-blue-50 border-blue-200">
        <h3 className="text-sm font-semibold text-blue-900 mb-2">Your HIPAA Rights</h3>
        <ul className="text-sm text-blue-800 space-y-1">
          <li>You have the right to request an accounting of disclosures of your PHI.</li>
          <li>Healthcare providers must respond within 60 days (one 30-day extension allowed).</li>
          <li>First accounting in any 12-month period is free; subsequent requests may have a fee.</li>
          <li>Break glass emergency access is logged and reviewed for appropriateness.</li>
        </ul>
      </Card>
    </div>
  );
}
