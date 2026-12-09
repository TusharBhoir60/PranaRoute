import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { api } from '@/api/client'
import { useIncidentRecovery } from '@/api/useIncidentRecovery'
import { CrewSummary, Incident, RankResponse } from '@/api/types'
import { HoldStatus, IncidentTimeline } from '@/components/IncidentCoordination'
import { REQUEST_LABELS, useClock } from '@/components/incidentStatus'
import WorkflowDialog from '@/components/WorkflowDialog'
import IncidentCard from '../crew/IncidentCard'
import { RankingResults } from '../crew/RankModal'

export default function DispatchDashboard() {
  const [selectedId, setSelectedId] = useState<string>()
  const [creating, setCreating] = useState(false)
  const [updatedRank, setUpdatedRank] = useState<RankResponse>()
  const client = useQueryClient()
  const localNow = useClock()
  const incidents = useQuery<Incident[]>({ queryKey: ['incidents'], queryFn: () => api.listIncidents(), refetchInterval: 4000 })
  const facilities = useQuery({ queryKey: ['facilities'], queryFn: () => api.listHospitals() })
  const crews = useQuery<CrewSummary[]>({ queryKey: ['crews'], queryFn: () => api.listCrews() })
  const { snapshot, snapshotReceivedAt, stale, refresh } = useIncidentRecovery(selectedId)
  const now = snapshot ? Date.parse(snapshot.snapshot_at) + (localNow - snapshotReceivedAt) : localNow
  const incident = snapshot?.incident ?? incidents.data?.find((entry) => entry.id === selectedId)
  const rank = updatedRank?.incident_id === selectedId ? updatedRank : snapshot?.latest_rank
  const requests = snapshot?.requests ?? []
  const events = snapshot?.events ?? []
  const hold = snapshot?.active_hold
  const destination = facilities.data?.find((facility) => facility.id === incident?.destination_facility_id)?.display_name
  const route = rank?.ranked.find((facility) => facility.facility_id === incident?.destination_facility_id)
  const isActive = (item: Incident) => item.state !== 'CANCELLED' && item.state !== 'HANDED_OVER'
  const active = (incidents.data ?? []).filter(isActive)
  const completed = (incidents.data ?? []).filter((item) => !isActive(item))
  const alerts: string[] = []
  if (requests.some((request) => request.state === 'TIMED_OUT')) {
    alerts.push('A hospital request timed out. Review alternate offers or manual coordination.')
  }
  if (requests.some((request) => request.state === 'REJECTED')) {
    alerts.push('A hospital declined the request. Review alternate offers or coordinate diversion.')
  }
  if (requests.some((request) => request.state === 'CAPACITY_CONFLICT')) {
    alerts.push('Capacity conflict blocked resource reservation.')
  }
  if (events.some((event) => event.event_type === 'destination.changed' && event.payload?.forced)) {
    alerts.push('Crew safety diversion recorded; current destination has no automatic hold.')
  }
  if (hold?.at_risk) {
    alerts.push('Active hold is at risk after a facility capacity change.')
  }

  const mutate = useMutation({
    mutationFn: (operation: () => Promise<unknown>) => operation(),
    onSettled: async () => {
      await Promise.all([refresh(), client.invalidateQueries({ queryKey: ['incidents'] })])
    },
  })

  const createDraft = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const crewId = String(form.get('crew_id'))
    const location = String(form.get('location_ref')).trim()
    mutate.mutate(async () => {
      const created = await api.createIncident({ crew_id: crewId, location_ref: location })
      setSelectedId(created.id)
      setCreating(false)
    })
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dispatch Dashboard</h1>
          <p className="text-sm text-gray-600">Monitor synthetic transport and receiving coordination.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-primary btn-sm" onClick={() => { mutate.reset(); setCreating(true) }}>
            <Plus className="mr-1.5 h-4 w-4" /> New Draft Incident
          </button>
          <button className="btn-secondary btn-sm" onClick={() => { void incidents.refetch(); void refresh() }}>Refresh Incidents</button>
        </div>
      </header>
      {incidents.isError && <p role="alert" className="text-danger-700">Could not refresh the active incident list.</p>}
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(15rem,1fr)_minmax(0,2fr)]">
        <section aria-label="Active dispatch incidents" className="space-y-3">
          <h2 className="font-semibold">Active incidents</h2>
          {incidents.isPending ? <p>Loading incidents…</p> : active.length === 0 && <p>No active incidents.</p>}
          {active.map((entry) => (
            <IncidentCard key={entry.id} incident={entry} selected={entry.id === selectedId}
              onSelect={() => { mutate.reset(); setSelectedId(entry.id) }} />
          ))}
          {completed.length > 0 && <h2 className="pt-2 font-semibold">Completed incidents</h2>}
          {completed.map((entry) => (
            <IncidentCard key={entry.id} incident={entry} selected={entry.id === selectedId}
              onSelect={() => { mutate.reset(); setSelectedId(entry.id) }} />
          ))}
        </section>
        {incident && (
          <section aria-label="Dispatch incident details" className="card space-y-4 p-4">
            <h2 className="font-semibold">Incident #{incident.id.slice(0, 8)}</h2>
            {stale && <p className="text-warning-800" role="alert">Coordination details may be stale.</p>}
            {alerts.length > 0 && (
              <div role="alert" aria-label="Coordination alerts" className="space-y-1 rounded-lg bg-warning-50 p-3 text-sm text-warning-900">
                {alerts.map((message) => <p key={message}>{message}</p>)}
              </div>
            )}
            <figure aria-label="Synthetic transport schematic" className="rounded-lg border border-gray-200 p-4">
              <figcaption className="mb-3 text-sm font-semibold">Transport schematic</figcaption>
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span>{incident.location_ref}</span>
                <span aria-hidden="true">→</span>
                <span>{destination ?? 'Destination pending crew decision'}</span>
              </div>
              <p className="mt-2 text-sm text-gray-600">
                {route ? `Fixture ETA ${route.travel_minutes} min` : 'Fixture ETA unavailable'}
              </p>
              <p className="mt-1 text-xs text-gray-500">
                Synthetic fixture schematic · no live telemetry or road traffic. Crew controls destination changes.
              </p>
            </figure>
            <HoldStatus hold={hold} stale={stale} now={now} />
            {requests.length > 0 && (
              <ul aria-label="Hospital request status" className="space-y-1 text-sm">
                {requests.map((request) => (
                  <li key={request.id}>
                    {facilities.data?.find((facility) => facility.id === request.facility_id)?.display_name ?? 'Hospital'}
                    {' · '}{REQUEST_LABELS[request.state]}
                  </li>
                ))}
              </ul>
            )}
            {mutate.error && !creating && <p role="alert" className="text-danger-700">{mutate.error.message}</p>}
            {(incident.state === 'CREATED' || incident.state === 'EN_ROUTE') && (
              <div className="flex flex-wrap gap-2">
                <button className="btn-secondary btn-sm" disabled={stale || mutate.isPending}
                  onClick={() => mutate.mutate(async () => setUpdatedRank(await api.rankHospitals(incident.id, {
                    location_ref: incident.location_ref, expected_state_version: incident.state_version,
                  })))}>Refresh Hospital Ranking</button>
                {route && rank && incident.state === 'EN_ROUTE' && !hold && !requests.some((request) => request.state === 'PENDING' || request.state === 'ACCEPTED_OFFER') && (
                  <button className="btn-primary btn-sm" disabled={stale || mutate.isPending}
                    onClick={() => mutate.mutate(() => api.createRequest(incident.id, {
                      facility_id: route.facility_id,
                      rank_snapshot_id: rank.rank_snapshot_id,
                      expected_state_version: incident.state_version,
                      expected_destination_revision: incident.destination_revision,
                    }))}>Request Selected Hospital</button>
                )}
              </div>
            )}
            {rank && <RankingResults rank={rank} />}
            <IncidentTimeline events={events} />
          </section>
        )}
      </div>

      {creating && (
        <WorkflowDialog title="New Draft Incident" onClose={() => setCreating(false)}>
          {mutate.error && <p role="alert" className="text-danger-700">{mutate.error.message}</p>}
          <form className="space-y-3" onSubmit={createDraft}>
            <div>
              <label htmlFor="dispatch-crew" className="label">Assigned crew</label>
              <select id="dispatch-crew" name="crew_id" className="input" required defaultValue="">
                <option value="">Select crew</option>
                {(crews.data ?? []).map((crew) => (
                  <option key={crew.id} value={crew.id}>{crew.demo_label}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="dispatch-location" className="label">Location</label>
              <input id="dispatch-location" name="location_ref" className="input" required maxLength={200} placeholder="Andheri Station, Mumbai" />
            </div>
            <button className="btn-primary" disabled={mutate.isPending || !crews.data?.length}>Create Draft Incident</button>
          </form>
        </WorkflowDialog>
      )}
    </div>
  )
}
