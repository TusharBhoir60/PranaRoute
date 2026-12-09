import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Plus } from 'lucide-react'
import { api } from '@/api/client'
import { useIncidentRecovery } from '@/api/useIncidentRecovery'
import { Incident, RankResponse } from '@/api/types'
import { HoldStatus, IncidentTimeline } from '@/components/IncidentCoordination'
import { REQUEST_LABELS, useClock } from '@/components/incidentStatus'
import WorkflowDialog from '@/components/WorkflowDialog'
import { useAuthStore } from '@/features/auth/store'
import IncidentCard from './IncidentCard'
import CreateIncidentModal from './CreateIncidentModal'
import DestinationModal from './DestinationModal'
import RequestModal from './RequestModal'

type Dialog = 'create' | 'intake' | 'destination' | 'request' | 'vitals' | 'arrival' | 'diversion' | null

const ACUITY = [['RED', 'Red'], ['YELLOW', 'Yellow'], ['GREEN', 'Green']]
const VITALS = [
  ['heart_rate', 'Heart rate (bpm)', 0, 300],
  ['spo2', 'Oxygen saturation (%)', 0, 100],
  ['systolic_bp', 'Systolic blood pressure (mmHg)', 0, 300],
  ['diastolic_bp', 'Diastolic blood pressure (mmHg)', 0, 250],
] as const

export default function CrewDashboard() {
  const queryClient = useQueryClient()
  const user = useAuthStore((state) => state.user)
  const [selectedId, setSelectedId] = useState<string>()
  const [dialog, setDialog] = useState<Dialog>(null)
  const [newRank, setNewRank] = useState<RankResponse>()
  const [confirmedIntake, setConfirmedIntake] = useState<string[]>([])
  const localNow = useClock()
  const incidents = useQuery<Incident[]>({ queryKey: ['incidents'], queryFn: () => api.listIncidents(), refetchInterval: 4000 })
  const hospitals = useQuery({ queryKey: ['facilities'], queryFn: () => api.listHospitals() })
  const { snapshot, snapshotReceivedAt, stale, refresh } = useIncidentRecovery(selectedId)
  const now = snapshot ? Date.parse(snapshot.snapshot_at) + (localNow - snapshotReceivedAt) : localNow
  const fromList = incidents.data?.find((item) => item.id === selectedId)
  const incident = snapshot?.incident && snapshot.incident.state_version >= (fromList?.state_version ?? 0)
    ? snapshot.incident : fromList
  const rank = (newRank?.incident_id === selectedId ? newRank : null) ?? snapshot?.latest_rank
  const requests = snapshot?.requests ?? []
  const pending = requests.find((request) => request.state === 'PENDING' && Date.parse(request.expires_at) > now)
  const offer = requests.find((request) => request.state === 'ACCEPTED_OFFER' && request.offer_expires_at
    && Date.parse(request.offer_expires_at) > now && request.destination_revision === incident?.destination_revision)
  const hold = snapshot?.active_hold
  const validHold = hold && hold.state === 'ACTIVE' && Date.parse(hold.expires_at) > now
  const hasIntake = !!selectedId && (confirmedIntake.includes(selectedId)
    || !!snapshot?.events.some((event) => event.event_type === 'intake.confirmed') || !!rank)
  const facilities = hospitals.data ?? []
  const destinationName = facilities.find((facility) => facility.id === incident?.destination_facility_id)?.display_name
  const active = (item: Incident) => item.state !== 'CANCELLED' && item.state !== 'HANDED_OVER'

  const action = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onSettled: async () => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ['incidents'] }), refresh()])
    },
  })

  const open = (name: Dialog) => {
    action.reset()
    setDialog(name)
  }
  const run = (operation: () => Promise<unknown>, nextDialog: Dialog = null) => {
    action.mutate(operation, { onSuccess: () => setDialog(nextDialog) })
  }
  const error = action.error?.message

  const rankHospitals = () => {
    if (!incident) return
    run(async () => setNewRank(await api.rankHospitals(incident.id, {
      expected_state_version: incident.state_version,
      location_ref: incident.location_ref,
    })), 'destination')
  }

  const confirmIntake = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!incident) return
    const data = new FormData(event.currentTarget)
    run(async () => {
      await api.confirmIntake(incident.id, {
        origin: incident.location_ref,
        pathway_code: String(data.get('pathway')),
        acuity_code: String(data.get('acuity')),
        observed_at: new Date().toISOString(),
        expected_state_version: incident.state_version,
      })
      setConfirmedIntake((ids) => [...ids, incident.id])
    })
  }

  const saveVitals = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!incident) return
    const form = new FormData(event.currentTarget)
    const vitals = Object.fromEntries(VITALS
      .filter(([key]) => form.get(key) !== '')
      .map(([key]) => [key, Number(form.get(key))]))
    run(async () => {
      if (Object.keys(vitals).length === 0) throw new Error('Enter at least one synthetic measurement.')
      await api.submitVitals(incident.id, {
        sample_id: crypto.randomUUID(),
        observation_time: new Date().toISOString(),
        vitals,
        expected_state_version: incident.state_version,
      })
    })
  }

  const divert = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!incident) return
    const data = new FormData(event.currentTarget)
    run(() => api.divertIncident(incident.id, {
      facility_id: String(data.get('facility')),
      expected_state_version: incident.state_version,
      expected_destination_revision: incident.destination_revision,
      reason: 'CREW_SAFETY_DIVERSION',
    }))
  }

  const list = incidents.data ?? []
  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Crew Dashboard</h1>
          {user?.crew_label && <p className="text-sm text-gray-600">Assigned crew · {user.crew_label}</p>}
        </div>
        <button className="btn-primary" disabled={!user?.crew_id} onClick={() => open('create')}>
          <Plus className="mr-2 h-4 w-4" /> New Incident
        </button>
      </header>
      {!user?.crew_id && <p role="status">Your account has no active crew assignment.</p>}
      {incidents.isError && <p role="alert">Unable to retrieve incidents. <button className="underline" onClick={() => incidents.refetch()}>Retry</button></p>}
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(15rem,1fr)_minmax(0,2fr)]">
        <section aria-label="Crew incidents" className="space-y-3">
          <h2 className="font-semibold">Active incidents</h2>
          {incidents.isPending ? <p>Loading incidents…</p> : !list.some(active) && <p>No active incidents.</p>}
          {list.filter(active).map((item) => (
            <IncidentCard key={item.id} incident={item} selected={item.id === selectedId} onSelect={() => { open(null); setSelectedId(item.id) }} />
          ))}
          {list.some((item) => !active(item)) && <h2 className="font-semibold">Completed incidents</h2>}
          {list.filter((item) => !active(item)).map((item) => (
            <IncidentCard key={item.id} incident={item} selected={item.id === selectedId} onSelect={() => { open(null); setSelectedId(item.id) }} />
          ))}
        </section>

        {incident && (
          <section aria-label="Selected incident" className="card space-y-4 p-4">
            <div>
              <h2 className="font-semibold">Incident #{incident.id.slice(0, 8)}</h2>
              <p>{incident.location_ref}</p>
              <p>Destination · {destinationName ?? 'Awaiting crew decision'}</p>
            </div>
            {stale && (
              <p role="alert" className="rounded-lg bg-warning-50 p-3 text-sm text-warning-800">
                Incident data may be stale. Coordinate transport with dispatch while updates recover.
              </p>
            )}
            <div aria-label="Coordination status" className="space-y-2 text-sm">
              <HoldStatus hold={hold} stale={stale} now={now} />
              {requests.length > 0 && (
                <ul className="space-y-1">
                  {requests.map((request) => (
                    <li key={request.id}>
                      {facilities.find((facility) => facility.id === request.facility_id)?.display_name ?? `Hospital ${request.facility_id.slice(0, 8)}`}
                      {' · '}{REQUEST_LABELS[request.state]}
                      {request.state === 'PENDING' && ` · expires ${new Date(request.expires_at).toLocaleTimeString()}`}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {error && !dialog && <p role="alert" className="text-danger-700">{error}</p>}
            {active(incident) && (
              <div className="flex flex-wrap gap-2">
                {incident.state === 'CREATED' && (
                  <button className="btn-primary btn-sm" disabled={action.isPending || stale} onClick={() => open('intake')}>Confirm Intake</button>
                )}
                {incident.state === 'CREATED' && (
                  <button className="btn-secondary btn-sm" disabled={action.isPending} onClick={() => run(() => api.markEnRoute(
                    incident.id, { expected_state_version: incident.state_version },
                  ))}>Start Transport</button>
                )}
                {incident.state !== 'ARRIVED' && (
                  <>
                    <button className="btn-secondary btn-sm" disabled={action.isPending || stale || !hasIntake} onClick={rankHospitals}>Rank Hospitals</button>
                    {rank && (
                      <button className="btn-secondary btn-sm" disabled={action.isPending || stale} onClick={() => open('destination')}>View Ranking</button>
                    )}
                    {rank && incident.state === 'EN_ROUTE' && incident.destination_facility_id && !pending && !validHold && !offer && (
                      <button className="btn-primary btn-sm" disabled={action.isPending || stale} onClick={() => open('request')}>Send Hospital Request</button>
                    )}
                    {incident.state === 'EN_ROUTE' && (
                      <button className="btn-warning btn-sm" disabled={action.isPending} onClick={() => open('diversion')}>Safety Diversion</button>
                    )}
                  </>
                )}
                {offer && (
                  <button className="btn-primary btn-sm" disabled={action.isPending || stale || !!validHold} onClick={() => run(() => api.acceptAlternate(offer.id, {
                    expected_request_version: offer.version,
                    expected_destination_revision: offer.destination_revision,
                  }))}>Confirm Alternate Destination</button>
                )}
                {validHold && (
                  <button className="btn-secondary btn-sm" disabled={action.isPending || stale} onClick={() => run(() => api.releaseHold(hold.id, {
                    expected_hold_version: hold.version,
                    reason: 'CREW_RELEASE',
                  }))}>Release Hold</button>
                )}
                {hasIntake && <button className="btn-secondary btn-sm" disabled={action.isPending || stale} onClick={() => open('vitals')}>Record Synthetic Vitals</button>}
                {incident.state === 'EN_ROUTE' && (
                  <button className="btn-primary btn-sm" disabled={action.isPending || stale} onClick={() => open('arrival')}>Confirm Arrival</button>
                )}
              </div>
            )}
            {incident.handover_accounting_status && <p>Handover accounting · {incident.handover_accounting_status}</p>}
            <IncidentTimeline events={snapshot?.events ?? []} />
          </section>
        )}
      </div>

      {dialog === 'create' && user?.crew_id && (
        <CreateIncidentModal onClose={() => open(null)} userCrewId={user.crew_id} userCrewLabel={user.crew_label ?? user.login}
          onSubmit={(data) => run(async () => { const created = await api.createIncident(data); setSelectedId(created.id) })}
          error={error} isLoading={action.isPending} />
      )}
      {dialog === 'destination' && incident && rank && (
        <DestinationModal onClose={() => open(null)} incident={incident} rank={rank}
          onSubmit={(data) => run(() => api.confirmDestination(incident.id, data))}
          error={error} isLoading={action.isPending || stale || !!validHold || !!pending || !!offer} />
      )}
      {dialog === 'request' && incident && rank && (
        <RequestModal onClose={() => open(null)} incident={incident} rank={rank}
          onSubmit={(data) => run(() => api.createRequest(incident.id, data))}
          error={error} isLoading={action.isPending || stale} />
      )}
      {dialog === 'intake' && incident && (
        <WorkflowDialog title="Confirm Intake" onClose={() => open(null)}>
          {error && <p role="alert" className="text-danger-700">{error}</p>}
          <form className="space-y-3" onSubmit={confirmIntake}>
            <p>Origin · {incident.location_ref}</p>
            <label htmlFor="pathway_code" className="label">Clinical pathway</label>
            <select id="pathway_code" className="input" name="pathway" required defaultValue="">
              <option value="">Select clinician-entered pathway</option>
              <option value="STEMI_SUSPECTED">Suspected STEMI</option>
            </select>
            <label htmlFor="acuity_code" className="label">Acuity</label>
            <select id="acuity_code" className="input" name="acuity" required defaultValue="">
              <option value="">Select clinician-entered acuity</option>
              {ACUITY.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <button className="btn-primary" disabled={action.isPending || stale}>Save Intake</button>
          </form>
        </WorkflowDialog>
      )}
      {dialog === 'vitals' && incident && (
        <WorkflowDialog title="Record Synthetic Vitals" onClose={() => open(null)}>
          {error && <p role="alert" className="text-danger-700">{error}</p>}
          <form className="space-y-3" onSubmit={saveVitals}>
            {VITALS.map(([key, label, min, max]) => (
              <div key={key}>
                <label htmlFor={key} className="label">{label}</label>
                <input id={key} name={key} className="input" inputMode="numeric" type="number" min={min} max={max} />
              </div>
            ))}
            <button className="btn-primary" disabled={action.isPending || stale}>Save Vitals</button>
          </form>
        </WorkflowDialog>
      )}
      {dialog === 'arrival' && incident && (
        <WorkflowDialog title="Confirm Arrival" onClose={() => open(null)}>
          {error && <p role="alert" className="text-danger-700">{error}</p>}
          <p>Record crew arrival at {destinationName ?? 'the manual destination'}.</p>
          <button className="btn-primary" disabled={action.isPending || stale} onClick={() => run(() => api.markArrived(incident.id, {
            expected_state_version: incident.state_version,
            expected_destination_revision: incident.destination_revision,
          }))}>Record Arrival</button>
        </WorkflowDialog>
      )}
      {dialog === 'diversion' && incident && (
        <WorkflowDialog title="Safety Diversion" onClose={() => open(null)}>
          {error && <p role="alert" className="text-danger-700">{error}</p>}
          <p>Crew may divert immediately for safety. Tell dispatch if the software cannot record the change.</p>
          <form className="space-y-3" onSubmit={divert}>
            <label htmlFor="diversion-facility" className="label">New destination</label>
            <select id="diversion-facility" name="facility" className="input" required defaultValue="">
              <option value="">Select destination</option>
              {facilities.filter((facility) => facility.id !== incident.destination_facility_id).map((facility) => (
                <option key={facility.id} value={facility.id}>{facility.display_name}</option>
              ))}
            </select>
            <button className="btn-warning" disabled={action.isPending}>Confirm Safety Diversion</button>
          </form>
        </WorkflowDialog>
      )}
    </div>
  )
}
