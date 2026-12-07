import { Settings, AlertTriangle, RefreshCw, Database, ShieldCheck, Users } from 'lucide-react'
import { useState } from 'react'
import { api } from '@/api/client'

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState<'overview' | 'scenarios' | 'events'>('overview')

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Admin / Simulator</h1>
          <p className="text-gray-600 mt-1">Scenario reset, diagnostics, and evaluation</p>
        </div>
      </div>

      <div className="p-4 rounded-lg bg-warning-50 border border-warning-200">
        <div className="flex items-center gap-2 text-sm text-warning-800">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span><strong>SYNTHETIC DEMO:</strong> Admin controls are simulated only. Not for production use.</span>
        </div>
      </div>

      <div className="flex gap-4 border-b border-gray-200">
        {[
          { key: 'overview', label: 'Overview', icon: <ShieldCheck className="w-4 h-4" /> },
          { key: 'scenarios', label: 'Scenarios', icon: <Database className="w-4 h-4" /> },
          { key: 'events', label: 'Events', icon: <Users className="w-4 h-4" /> },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-6 py-3 text-sm font-medium border-b-2 ${
              activeTab === tab.key
                ? 'border-primary-600 text-primary-600'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && (
        <OverviewTab />
      )}
      {activeTab === 'scenarios' && (
        <ScenariosTab />
      )}
      {activeTab === 'events' && (
        <EventsTab />
      )}
    </div>
  )
}

function OverviewTab() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      <StatCard
        title="Demo Mode"
        value="ON"
        subtitle="Synthetic data only"
        icon={<ShieldCheck className="w-5 h-5 text-green-500" />}
      />
      <StatCard
        title="Facilities"
        value="8"
        subtitle="Synthetic Mumbai facilities"
        icon={<Users className="w-5 h-5 text-primary-500" />}
      />
      <StatCard
        title="Database"
        value="PostgreSQL"
        subtitle="Authoritative state store"
        icon={<Database className="w-5 h-5 text-blue-500" />}
      />
    </div>
  )
}

function ScenariosTab() {
  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900">Scenario Reset</h2>
      <p className="text-gray-600 text-sm">Reset all demo data to default synthetic state.</p>
      
      <div className="card p-5">
        <div className="space-y-4">
          <div>
            <label className="label">Scenario</label>
            <select className="input">
              <option value="default">Default STEMI Demo</option>
              <option value="closure">Simulated Route Closure</option>
              <option value="timeout">Request Timeout Demo</option>
              <option value="competing">Competing Crews / Single Bundle</option>
            </select>
          </div>
          <div className="flex gap-3">
            <button
              onClick={() => {}}
              className="btn-primary flex-1"
              disabled={true}
            >
              Reset Simulation
            </button>
            <button
              onClick={() => {}}
              className="btn-secondary flex-1"
              disabled={true}
            >
              Re-seed Data
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

function EventsTab() {
  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900">Event Timeline</h2>
      <p className="text-gray-600 text-sm">Persisted event log for incident state recovery.</p>
      
      <div className="card p-5">
        <div className="text-sm text-gray-500">
          Event timeline will display here during active incidents.
        </div>
      </div>
    </div>
  )
}

function StatCard({ title, value, subtitle, icon }: { title: string; value: string | number; subtitle: string; icon: React.ReactNode }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm text-gray-500">{title}</span>
        {icon}
      </div>
      <div className="text-2xl font-bold text-gray-900">{value}</div>
      <div className="text-xs text-gray-500">{subtitle}</div>
    </div>
  )
}