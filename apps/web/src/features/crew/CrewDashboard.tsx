import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, useEffect } from 'react'
import { Plus, Search, RefreshCw } from 'lucide-react'
import { api, wsManager } from '@/api/client'
import { Incident } from '@/api/types'
import IncidentCard from './IncidentCard'
import CreateIncidentModal from './CreateIncidentModal'
import RankModal from './RankModal'
import DestinationModal from './DestinationModal'
import RequestModal from './RequestModal'

export default function CrewDashboard() {
  const queryClient = useQueryClient()
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showRankModal, setShowRankModal] = useState(false)
  const [showDestinationModal, setShowDestinationModal] = useState(false)
  const [showRequestModal, setShowRequestModal] = useState(false)
  const [userCrewId, setUserCrewId] = useState<string | null>(null)
  const [userCrewLabel, setUserCrewLabel] = useState<string | null>(null)

  // Fetch current user's crew_id on mount
  useEffect(() => {
    const fetchUserCrew = async () => {
      try {
        const response = await api.getMe()
        const userData = response.data || response
        if (userData.crew_id) {
          setUserCrewId(userData.crew_id)
          setUserCrewLabel(`Crew ${userData.crew_id.slice(0, 8)}`)
        }
      } catch (err) {
        console.warn('Failed to fetch user crew:', err)
      }
    }
    fetchUserCrew()
  }, [])

  // WebSocket connection for selected incident
  useEffect(() => {
    if (selectedIncident) {
      wsManager.connect(selectedIncident.id, (data) => {
        // Handle WebSocket messages - could update local state or invalidate queries
        if (data.type === 'event') {
          queryClient.invalidateQueries({ queryKey: ['incidents'] })
          queryClient.invalidateQueries({ queryKey: ['rank', selectedIncident.id] })
        }
      })
    }
    return () => {
      wsManager.disconnect()
    }
  }, [selectedIncident, queryClient])

  // Fetch incidents
  const { data: incidentsData = [], isLoading, refetch } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => api.listIncidents(),
    refetchInterval: 10000,
  })

  const incidents: Incident[] = Array.isArray(incidentsData) ? incidentsData : []

  // Create incident mutation
  const createIncidentMutation = useMutation({
    mutationFn: (data: any) => api.createIncident(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      setShowCreateModal(false)
    },
  })

  // Rank hospitals mutation
  const rankMutation = useMutation({
    mutationFn: ({ incidentId, data }: { incidentId: string; data: any }) => api.rankHospitals(incidentId, data),
    onSuccess: (rankResponse) => {
      queryClient.setQueryData(['rank', selectedIncident?.id], rankResponse)
      setShowRankModal(false)
      setShowDestinationModal(true)
    },
  })

  // Confirm destination mutation
  const destinationMutation = useMutation({
    mutationFn: ({ incidentId, data }: { incidentId: string; data: any }) => api.confirmDestination(incidentId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      queryClient.invalidateQueries({ queryKey: ['rank'] })
      setShowDestinationModal(false)
      setShowRequestModal(true)
    },
  })

  // Create request mutation
  const requestMutation = useMutation({
    mutationFn: ({ incidentId, data }: { incidentId: string; data: any }) => api.createRequest(incidentId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      setShowRequestModal(false)
    },
  })

  // Get rank data for selected incident
  const { data: rankData } = useQuery({
    queryKey: ['rank', selectedIncident?.id],
    queryFn: () => selectedIncident ? api.rankHospitals(selectedIncident.id, { expected_state_version: selectedIncident.state_version, location_ref: selectedIncident.location_ref }) : null,
    enabled: !!selectedIncident && (selectedIncident.state === 'CREATED' || selectedIncident.state === 'EN_ROUTE'),
    staleTime: 30000,
  })

  const activeIncidents = incidents.filter((i: Incident) =>
    i.state === 'CREATED' || i.state === 'EN_ROUTE' || i.state === 'ARRIVED'
  )

  const completedIncidents = incidents.filter((i: Incident) => 
    i.state === 'HANDED_OVER' || i.state === 'CANCELLED'
  )

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Crew Dashboard</h1>
          <p className="text-gray-600 mt-1">Manage active incidents and hospital coordination</p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="btn-primary btn-lg"
          disabled={createIncidentMutation.isPending}
        >
          <Plus className="w-5 h-5 mr-2" />
          New Incident
        </button>
      </div>

      {/* Active Incidents */}
      <section aria-labelledby="active-incidents-heading">
        <div className="flex items-center justify-between mb-4">
          <h2 id="active-incidents-heading" className="text-lg font-semibold text-gray-900">
            Active Incidents ({activeIncidents.length})
          </h2>
          <button
            onClick={() => refetch()}
            disabled={isLoading}
            className="btn-ghost btn-sm"
            aria-label="Refresh incidents"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {isLoading ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <IncidentCardSkeleton key={i} />
            ))}
          </div>
        ) : activeIncidents.length === 0 ? (
          <div className="card p-12 text-center">
            <Search className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-1">No active incidents</h3>
            <p className="text-gray-500 mb-4">Create a new incident to get started</p>
            <button onClick={() => setShowCreateModal(true)} className="btn-primary">
              <Plus className="w-4 h-4 mr-2" />
              Create Incident
            </button>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {activeIncidents.map((incident) => (
              <IncidentCard
                key={incident.id}
                incident={incident}
                rankData={incident.id === selectedIncident?.id ? (rankData ?? undefined) : undefined}
                onSelect={() => setSelectedIncident(incident)}
                onRank={() => {
                  setSelectedIncident(incident)
                  setShowRankModal(true)
                }}
                onDestination={() => {
                  setSelectedIncident(incident)
                  setShowDestinationModal(true)
                }}
                onRequest={() => {
                  setSelectedIncident(incident)
                  setShowRequestModal(true)
                }}
                selected={incident.id === selectedIncident?.id}
              />
            ))}
          </div>
        )}
      </section>

      {/* Completed Incidents */}
      {completedIncidents.length > 0 && (
        <section aria-labelledby="completed-incidents-heading">
          <h2 id="completed-incidents-heading" className="text-lg font-semibold text-gray-900 mb-4">
            Completed ({completedIncidents.length})
          </h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {completedIncidents.map((incident) => (
              <IncidentCard
                key={incident.id}
                incident={incident}
                onSelect={() => setSelectedIncident(incident)}
                selected={incident.id === selectedIncident?.id}
              />
            ))}
          </div>
        </section>
      )}

      {/* Modals */}
      <CreateIncidentModal
        isOpen={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        onSubmit={createIncidentMutation.mutate}
        isLoading={createIncidentMutation.isPending}
        userCrewId={userCrewId ?? undefined}
        userCrewLabel={userCrewLabel ?? undefined}
      />

      {selectedIncident && (
        <>
          <RankModal
            isOpen={showRankModal}
            onClose={() => setShowRankModal(false)}
            incident={selectedIncident}
            onSubmit={(data) => rankMutation.mutate({ incidentId: selectedIncident.id, data })}
            isLoading={rankMutation.isPending}
          />

          <DestinationModal
            isOpen={showDestinationModal}
            onClose={() => setShowDestinationModal(false)}
            incident={selectedIncident}
            rankData={rankData ?? undefined}
            onSubmit={(data) => destinationMutation.mutate({ incidentId: selectedIncident.id, data: { facility_id: data.facility_id, expected_state_version: selectedIncident.state_version, expected_destination_revision: selectedIncident.destination_revision, rank_snapshot_id: rankData?.rank_snapshot_id } })}
            isLoading={destinationMutation.isPending}
          />

          <RequestModal
            isOpen={showRequestModal}
            onClose={() => setShowRequestModal(false)}
            incident={selectedIncident}
            rankData={rankData ?? undefined}
            onSubmit={(data) => requestMutation.mutate({ incidentId: selectedIncident.id, data: { facility_id: data.facility_id, expected_state_version: selectedIncident.state_version, expected_destination_revision: selectedIncident.destination_revision, rank_snapshot_id: rankData?.rank_snapshot_id } })}
            isLoading={requestMutation.isPending}
          />
        </>
      )}
    </div>
  )
}

// Skeleton component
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