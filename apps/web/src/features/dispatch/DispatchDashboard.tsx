import { MapPin, RefreshCw, AlertTriangle, HeartPulse } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { Incident } from '@/api/types'
import LoadingSpinner from '@/components/LoadingSpinner'
import IncidentCard from '../crew/IncidentCard'

export default function DispatchDashboard() {
  const { data: incidentsData = [], isLoading, refetch } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => api.listIncidents(),
    refetchInterval: 10000,
  })

  const incidents: Incident[] = Array.isArray(incidentsData) ? incidentsData : []

  const activeIncidents = incidents.filter((i: Incident) => 
    i.state === 'CREATED' || i.state === 'EN_ROUTE' || i.state === 'ARRIVED'
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dispatch Dashboard</h1>
          <p className="text-gray-600 mt-1">Monitor active incidents and coordinate resources</p>
        </div>
        <button onClick={() => refetch()} disabled={isLoading} className="btn-ghost btn-sm">
          <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      <div className="p-4 rounded-lg bg-warning-50 border border-warning-200">
        <div className="flex items-center gap-2 text-sm text-warning-800">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span><strong>SYNTHETIC DEMO:</strong> Simulated incidents only. No real dispatch integration.</span>
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => <IncidentCardSkeleton key={i} />)}
        </div>
      ) : activeIncidents.length === 0 ? (
        <div className="card p-12 text-center">
          <MapPin className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-1">No active incidents</h3>
          <p className="text-gray-500">Incidents created by crew will appear here</p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {activeIncidents.map((incident) => (
            <IncidentCard
              key={incident.id}
              incident={incident}
              onSelect={() => {}}
              selected={false}
            />
          ))}
        </div>
      )}
    </div>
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