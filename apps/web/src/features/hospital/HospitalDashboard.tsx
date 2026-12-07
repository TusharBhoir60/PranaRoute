import { Shield, AlertTriangle, Clock, CheckCircle, XCircle, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { Incident } from '@/api/types'
import LoadingSpinner from '@/components/LoadingSpinner'

const STATE_COLORS: Record<string, string> = {
  PENDING: 'bg-warning-50 text-warning-700 border-warning-200',
  ACCEPTED_HELD: 'bg-primary-50 text-primary-700 border-primary-200',
  ACCEPTED_OFFER: 'bg-blue-50 text-blue-700 border-blue-200',
  REJECTED: 'bg-danger-50 text-danger-700 border-danger-200',
  TIMED_OUT: 'bg-gray-50 text-gray-700 border-gray-200',
  CANCELLED: 'bg-gray-50 text-gray-700 border-gray-200',
  CAPACITY_CONFLICT: 'bg-danger-50 text-danger-700 border-danger-200',
}

const STATE_LABELS: Record<string, string> = {
  PENDING: 'Pending',
  ACCEPTED_HELD: 'Accepted - Held',
  ACCEPTED_OFFER: 'Accepted - Offer',
  REJECTED: 'Rejected',
  TIMED_OUT: 'Timed Out',
  CANCELLED: 'Cancelled',
  CAPACITY_CONFLICT: 'Capacity Conflict',
}

interface HospitalRequestItem {
  id: string
  incident_id: string
  facility_id: string
  destination_revision: number
  state: string
  kind: string
  bundle: Record<string, number>
  expires_at: string
  offer_expires_at: string | null
  created_at: string
}

export default function HospitalDashboard() {
  const [activeTab, setActiveTab] = useState<'incoming' | 'capacity'>('incoming')

  const { data: incomingRequestsData = [], isLoading } = useQuery({
    queryKey: ['hospital-requests'],
    queryFn: () => api.listHospitalRequests('demo-facility-id'),
    refetchInterval: 5000,
  })

  const incomingRequests: HospitalRequestItem[] = Array.isArray(incomingRequestsData) ? incomingRequestsData : []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Hospital Dashboard</h1>
          <p className="text-gray-600 mt-1">Incoming requests and capacity management</p>
        </div>
        <button onClick={() => {}} className="btn-ghost btn-sm">
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* Demo warning */}
      <div className="p-4 rounded-lg bg-warning-50 border border-warning-200">
        <div className="flex items-center gap-2 text-sm text-warning-800">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span><strong>SYNTHETIC DEMO:</strong> Simulated hospital coordination only.</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-4 border-b border-gray-200">
        <button
          onClick={() => setActiveTab('incoming')}
          className={`px-6 py-3 text-sm font-medium border-b-2 ${
            activeTab === 'incoming'
              ? 'border-primary-600 text-primary-600'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          Incoming Requests ({incomingRequests.length})
        </button>
        <button
          onClick={() => setActiveTab('capacity')}
          className={`px-6 py-3 text-sm font-medium border-b-2 ${
            activeTab === 'capacity'
              ? 'border-primary-600 text-primary-600'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          Capacity Status
        </button>
      </div>

      {activeTab === 'incoming' ? (
        <IncomingRequestsTab requests={incomingRequests} isLoading={isLoading} />
      ) : (
        <CapacityTab />
      )}
    </div>
  )
}

function IncomingRequestsTab({ requests, isLoading }: { requests: HospitalRequestItem[]; isLoading: boolean }) {
  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((i) => (
          <IncidentCardSkeleton key={i} />
        ))}
      </div>
    )
  }

  if (requests.length === 0) {
    return (
      <div className="card p-12 text-center">
        <Shield className="w-12 h-12 text-gray-300 mx-auto mb-4" />
        <h3 className="text-lg font-medium text-gray-900 mb-1">No incoming requests</h3>
        <p className="text-gray-500">Requests from ambulances will appear here</p>
      </div>
    )
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {requests.map((req) => (
        <RequestCard key={req.id} request={req} />
      ))}
    </div>
  )
}

function CapacityTab() {
  return (
    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
      <CapacityCard
        title="Cath Lab Slots"
        free={2}
        total={2}
        status="OPEN"
        dataQuality="HIGH"
      />
      <CapacityCard
        title="Monitored Beds"
        free={4}
        total={5}
        status="OPEN"
        dataQuality="HIGH"
      />
      <CapacityCard
        title="Receiving Bays"
        free={3}
        total={3}
        status="OPEN"
        dataQuality="MEDIUM"
      />
    </div>
  )
}

function CapacityCard({ title, free, total, status, dataQuality }: { title: string; free: number; total: number; status: string; dataQuality: string }) {
  const qualityColor = {
    HIGH: 'bg-green-100 text-green-700',
    MEDIUM: 'bg-yellow-100 text-yellow-700',
    LOW: 'bg-orange-100 text-orange-700',
    UNKNOWN: 'bg-gray-100 text-gray-700',
  }[dataQuality]

  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-3">
        <span className="font-medium text-gray-900">{title}</span>
        <span className={`px-2 py-1 rounded text-xs font-medium ${qualityColor}`}>{dataQuality}</span>
      </div>
      <div className="text-3xl font-bold text-gray-900 mb-1">{free}</div>
      <div className="text-xs text-gray-500 mb-3">
        {free} of {total} staffed units free
      </div>
      <div className="flex items-center gap-2 text-sm">
        <span className={`w-2.5 h-2.5 rounded-full ${status === 'OPEN' ? 'bg-green-500' : 'bg-red-500'}`} />
        <span className="text-gray-600 capitalize">{status}</span>
      </div>
    </div>
  )
}

function RequestCard({ request }: { request: HospitalRequestItem }) {
  const colorClass = STATE_COLORS[request.state] || STATE_COLORS.PENDING
  const stateLabel = STATE_LABELS[request.state] || request.state
  const expiresAt = new Date(request.expires_at)
  const now = new Date()
  const secondsRemaining = Math.max(0, Math.floor((expiresAt.getTime() - now.getTime()) / 1000))

  return (
    <article className={`card p-4 border transition-all ${colorClass.replace('bg-', 'border-')}`}>
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className={`p-2 rounded-lg ${colorClass}`}>
            {request.state === 'PENDING' && (
              <svg className="w-4 h-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
              </svg>
            )}
            {request.state === 'ACCEPTED_HELD' && <CheckCircle className="w-4 h-4 text-green-500" />}
            {request.state === 'ACCEPTED_OFFER' && <Clock className="w-4 h-4 text-blue-500" />}
            {request.state === 'REJECTED' || request.state === 'TIMED_OUT' || request.state === 'CAPACITY_CONFLICT' && <XCircle className="w-4 h-4 text-red-500" />}
          </div>
          <div>
            <h4 className="font-semibold text-gray-900 truncate">Incident {request.incident_id.slice(0, 8)}</h4>
            <p className="text-sm text-gray-600">Request {request.id.slice(0, 8)}</p>
          </div>
        </div>
        <span className={`px-2 py-1 rounded text-xs font-medium ${colorClass}`}>
          {stateLabel}
        </span>
      </div>

      <div className="space-y-2 mb-3">
        <div className="flex items-center justify-between text-sm">
          <span className="text-gray-500">Bundle:</span>
          <span className="font-medium text-gray-900">
            {Object.entries(request.bundle).map(([resource, units]) => (
              <span key={resource}>{resource}: {units} units</span>
            ))}
          </span>
        </div>
        <div className="flex items-center justify-between text-sm">
          <span className="text-gray-500">Expires in:</span>
          <span className={`font-mono text-sm ${secondsRemaining < 10 ? 'text-danger-600 font-bold' : 'text-gray-700'}`}>
            {secondsRemaining}s
          </span>
        </div>
      </div>

      <div className="pt-3 border-t border-gray-100 flex gap-2">
        <button
          className="flex-1 btn-success btn-sm"
          disabled={request.state !== 'PENDING'}
          onClick={() => {}}
        >
          Accept
        </button>
        <button
          className="flex-1 btn-danger btn-sm"
          disabled={request.state !== 'PENDING'}
          onClick={() => {}}
        >
          Decline
        </button>
      </div>

      {secondsRemaining <= 0 && request.state === 'PENDING' && (
        <div className="mt-3 p-2 rounded-lg bg-danger-50 text-danger-700 text-xs text-center">
          Request has timed out
        </div>
      )}
    </article>
  )
}

function IncidentCardSkeleton() {
  return (
    <div className="card animate-pulse">
      <div className="card-body space-y-4">
        <div className="h-4 w-3/4 bg-gray-200 rounded" />
        <div className="h-4 w-1/2 bg-gray-200 rounded" />
        <div className="h-4 w-full bg-gray-200 rounded" />
        <div className="h-4 w-full bg-gray-200 rounded" />
        <div className="h-10 w-full bg-gray-200 rounded" />
      </div>
    </div>
  )
}