import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/client'
import { useIncidentRecovery } from '@/api/useIncidentRecovery'
import { Hospital, HospitalRequestListItem, Incident, OperationalStatus, ResourceCapacitySummary } from '@/api/types'
import { HoldStatus } from '@/components/IncidentCoordination'
import { REQUEST_LABELS, useClock } from '@/components/incidentStatus'
import WorkflowDialog from '@/components/WorkflowDialog'
import { useAuthStore } from '@/features/auth/store'

const REASONS = [
  ['CAPACITY_UNAVAILABLE', 'Staffed capacity unavailable'],
  ['SERVICE_UNAVAILABLE', 'Service unavailable'],
  ['CONTACT_DISPATCH', 'Coordinate through dispatch'],
]
const RESOURCE_LABELS: Record<string, string> = {
  CATH_LAB_SLOT: 'Cath lab slots',
  MONITORED_BED: 'Monitored beds',
  RECEIVING_BAY: 'Receiving bays',
  STROKE_BED: 'Stroke beds',
}

export default function HospitalDashboard() {
  const facilityId = useAuthStore((state) => state.user?.facility_id)
  const client = useQueryClient()
  const localNow = useClock()
  const [selected, setSelected] = useState<string>()
  const [declining, setDeclining] = useState<HospitalRequestListItem>()
  const [capacityEdit, setCapacityEdit] = useState<ResourceCapacitySummary>()
  const [renewing, setRenewing] = useState(false)
  const [handover, setHandover] = useState(false)
  const [pulseResult, setPulseResult] = useState('')
  const { snapshot, snapshotReceivedAt, stale, refresh } = useIncidentRecovery(selected, { websocket: false })
  const now = snapshot ? Date.parse(snapshot.snapshot_at) + (localNow - snapshotReceivedAt) : localNow

  const requests = useQuery<HospitalRequestListItem[]>({
    queryKey: ['hospital-requests', facilityId],
    queryFn: () => api.listHospitalRequests(facilityId!),
    enabled: Boolean(facilityId),
    refetchInterval: 3000,
  })
  const hospital = useQuery<Hospital>({
    queryKey: ['hospital', facilityId],
    queryFn: () => api.getHospital(facilityId!),
    enabled: Boolean(facilityId),
    refetchInterval: 4000,
  })
  const receiving = useQuery<Incident[]>({
    queryKey: ['incidents'],
    queryFn: () => api.listIncidents(),
    enabled: Boolean(facilityId),
    refetchInterval: 3000,
  })
  const incident = snapshot?.incident
  const hold = snapshot?.active_hold
  const verifiedHold = Boolean(hold && hold.state === 'ACTIVE' && !stale && Date.parse(hold.expires_at) > now)
  const preAlert = useQuery({
    queryKey: ['pre-alert', selected, incident?.state_version],
    queryFn: () => api.getPreAlert(selected!),
    enabled: Boolean(selected && verifiedHold),
  })
  const action = useMutation({
    mutationFn: (operation: () => Promise<unknown>) => operation(),
    onSettled: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ['hospital-requests', facilityId] }),
        client.invalidateQueries({ queryKey: ['hospital', facilityId] }),
        client.invalidateQueries({ queryKey: ['incidents'] }),
        client.invalidateQueries({ queryKey: ['pre-alert', selected] }),
        refresh(),
      ])
    },
  })
  const run = (operation: () => Promise<unknown>, onSuccess?: () => void) => action.mutate(operation, { onSuccess })
  const decline = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!declining) return
    const reason = String(new FormData(event.currentTarget).get('reason'))
    const body = { expected_request_version: declining.version, expected_destination_revision: declining.destination_revision, reason }
    run(() => declining.kind === 'ALTERNATE' ? api.rejectAlternateHospital(declining.id, body) : api.rejectRequest(declining.id, body),
      () => setDeclining(undefined))
  }
  const accept = (request: HospitalRequestListItem) => {
    const body = { expected_request_version: request.version, expected_destination_revision: request.destination_revision }
    run(() => request.kind === 'ALTERNATE' ? api.acceptAlternateHospital(request.id, body) : api.acceptRequest(request.id, body),
      () => { if (request.kind === 'SELECTED') setSelected(request.incident_id) })
  }
  const updateCapacity = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!facilityId || !capacityEdit) return
    const data = new FormData(event.currentTarget)
    run(async () => {
      const result = await api.submitReadiness(facilityId, {
        resource_type: capacityEdit.resource_type,
        source_event_id: crypto.randomUUID(),
        source_version: capacityEdit.version + 1,
        expected_capacity_version: capacityEdit.version,
        observed_at: new Date().toISOString(),
        count: Number(data.get('count')),
        operational_status: String(data.get('status')) as OperationalStatus,
        simulated: true,
      })
      setPulseResult(result.message)
    }, () => setCapacityEdit(undefined))
  }
  const error = action.error?.message
  const inDialog = declining || capacityEdit || renewing || handover

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl font-bold">Hospital Dashboard</h1>
        <p className="text-sm text-gray-600">{hospital.data?.display_name ?? 'Facility coordination'}</p>
      </header>
      {!facilityId && <p role="alert">Your account has no receiving facility assignment.</p>}
      {(requests.isError || hospital.isError || receiving.isError) && <p role="alert" className="text-danger-700">Could not refresh facility coordination.</p>}
      {error && !inDialog && <p role="alert" className="text-danger-700">{error}</p>}
      <div className="grid items-start gap-5 xl:grid-cols-2">
        <section aria-label="Incoming requests" className="space-y-3">
          <h2 className="font-semibold">Incoming requests</h2>
          {requests.isLoading && <p>Loading requests…</p>}
          {requests.data?.length === 0 && <p>No incoming requests.</p>}
          {requests.data?.map((request) => {
            const remaining = Math.max(0, Math.ceil((Date.parse(request.expires_at) - now) / 1000))
            const canRespond = request.state === 'PENDING' && remaining > 0 && !requests.isError
            return (
              <article key={request.id} aria-label={`Request for incident #${request.incident_id.slice(0, 8)}`} className="card space-y-2 p-3">
                <h3 className="font-semibold">Incident #{request.incident_id.slice(0, 8)}</h3>
                <p className="text-sm">{request.kind === 'ALTERNATE' ? 'Alternate offer request' : 'Selected destination request'}</p>
                <p className="text-sm font-medium">{request.state === 'PENDING' && !remaining ? 'Response window expired' : REQUEST_LABELS[request.state]}</p>
                {request.reason_code && <p className="text-sm">{request.reason_code.replace(/_/g, ' ').toLowerCase()}</p>}
                {request.state === 'PENDING' && <p className="text-sm">Response window · {remaining}s</p>}
                {request.offer_expires_at && request.state === 'ACCEPTED_OFFER' && (
                  <p className="text-sm">Offer expires at {new Date(request.offer_expires_at).toLocaleTimeString()}. Capacity has not been reserved.</p>
                )}
                {request.kind === 'SELECTED' && (
                  <p className="text-sm text-gray-600">{Object.entries(request.bundle).map(([resource, units]) => `${RESOURCE_LABELS[resource] ?? resource} ${units}`).join(' · ')}</p>
                )}
                {canRespond && (
                  <div className="flex flex-wrap gap-2">
                    <button className="btn-primary btn-sm" disabled={action.isPending} onClick={() => accept(request)}>
                      {request.kind === 'ALTERNATE' ? 'Accept Conditional Offer' : 'Accept Request'}
                    </button>
                    <button className="btn-secondary btn-sm" disabled={action.isPending} onClick={() => {
                      action.reset()
                      setDeclining(request)
                    }}>Decline Request</button>
                  </div>
                )}
              </article>
            )
          })}
        </section>

        <div className="space-y-5">
          <section aria-label="Receiving incidents" className="card space-y-3 p-4">
            <h2 className="font-semibold">Receiving incidents</h2>
            {receiving.data?.length === 0 && <p>No receiving incidents.</p>}
            <ul className="space-y-2">
              {receiving.data?.map((entry) => (
                <li key={entry.id}>
                  <button className="btn-secondary btn-sm" aria-pressed={selected === entry.id}
                    onClick={() => { action.reset(); setSelected(entry.id) }}>
                    Open Incident #{entry.id.slice(0, 8)}
                  </button>
                </li>
              ))}
            </ul>
            {incident && (
              <section aria-label="Receiving details" className="space-y-3 border-t border-gray-200 pt-3 text-sm">
                {stale && <p role="alert" className="text-warning-800">Receiving details may be stale.</p>}
                <h3 className="font-semibold">Incident #{incident.id.slice(0, 8)}</h3>
                <p>{incident.state === 'ARRIVED' ? 'Crew arrival recorded' : incident.state === 'HANDED_OVER' ? 'Handover completed' : 'Awaiting arrival'}</p>
                {incident.handover_accounting_status && <p>Handover accounting · {incident.handover_accounting_status}</p>}
                {incident.handover_accounting_status === 'UNRECONCILED' && (
                  <p role="status" className="text-warning-800">Handover recorded; resource accounting needs review.</p>
                )}
                <HoldStatus hold={hold} stale={stale} now={now} />
                {hold?.at_risk && !stale && (
                  <p role="alert" className="text-warning-800">Capacity changed — contact dispatch or crew; do not assume readiness.</p>
                )}
                {verifiedHold && hold && (
                  <div className="flex flex-wrap gap-2">
                    <button className="btn-secondary btn-sm" disabled={action.isPending} onClick={() => { action.reset(); setRenewing(true) }}>Renew Hold</button>
                    <button className="btn-secondary btn-sm" disabled={action.isPending} onClick={() => run(() => api.releaseHold(hold.id, {
                      expected_hold_version: hold.version, reason: 'HOSPITAL_RELEASE',
                    }))}>Release Hold</button>
                  </div>
                )}
                {verifiedHold && preAlert.data && (
                  <section aria-label="Synthetic pre-alert" className="rounded-lg bg-primary-50 p-3">
                    <h4 className="font-semibold">Synthetic pre-alert</h4>
                    <p>{preAlert.data.pathway_code} · {preAlert.data.acuity_code}</p>
                    {Object.entries(preAlert.data.vitals ?? {}).map(([key, value]) => (
                      <p key={key}>{key.replace(/_/g, ' ')} · {value}</p>
                    ))}
                    <p>Observed {new Date(preAlert.data.observed_at).toLocaleTimeString()}</p>
                  </section>
                )}
                {incident.state === 'ARRIVED' && (
                  <button className="btn-primary" disabled={stale || action.isPending} onClick={() => { action.reset(); setHandover(true) }}>
                    Hospital Handover
                  </button>
                )}
              </section>
            )}
          </section>

          <section aria-label="Resource availability" className="card space-y-3 p-4">
            <h2 className="font-semibold">Resource availability</h2>
            <p className="text-sm text-gray-600">Staffed free counts include units earmarked by active holds. Acceptance checks the complete bundle.</p>
            {pulseResult && <p role="status">{pulseResult}</p>}
            <ul className="space-y-2">
              {hospital.data?.resource_capacities?.map((capacity) => (
                <li key={capacity.resource_type} className="flex flex-wrap items-center justify-between gap-2 border-t py-2 text-sm">
                  <div>
                    <p className="font-medium">{RESOURCE_LABELS[capacity.resource_type] ?? capacity.resource_type} · {capacity.staffed_free_count} free</p>
                    <p className="text-gray-600">{capacity.operational_status.toLowerCase()} · Observed {new Date(capacity.observed_at).toLocaleString()}</p>
                  </div>
                  <button className="btn-secondary btn-sm" disabled={action.isPending || hospital.isError}
                    onClick={() => { action.reset(); setCapacityEdit(capacity) }}>Report {RESOURCE_LABELS[capacity.resource_type] ?? capacity.resource_type}</button>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
      {declining && (
        <WorkflowDialog title="Decline Hospital Request" onClose={() => setDeclining(undefined)}>
          {error && <p className="text-danger-700" role="alert">{error}</p>}
          <form className="space-y-3" onSubmit={decline}>
            <label className="label" htmlFor="decline-reason">Rejection reason</label>
            <select id="decline-reason" name="reason" className="input" required defaultValue="">
              <option value="">Select a reason</option>
              {REASONS.map(([code, label]) => <option value={code} key={code}>{label}</option>)}
            </select>
            <button className="btn-danger" disabled={action.isPending}>Confirm Decline</button>
          </form>
        </WorkflowDialog>
      )}
      {capacityEdit && (
        <WorkflowDialog title="Report Synthetic Capacity" onClose={() => setCapacityEdit(undefined)}>
          {error && <p className="text-danger-700" role="alert">{error}</p>}
          <form className="space-y-3" onSubmit={updateCapacity}>
            <p>{RESOURCE_LABELS[capacityEdit.resource_type] ?? capacityEdit.resource_type}</p>
            <label className="label" htmlFor="capacity-count">Staffed free units</label>
            <input className="input" id="capacity-count" name="count" type="number" required min={0} defaultValue={capacityEdit.staffed_free_count} />
            <label className="label" htmlFor="capacity-status">Operational status</label>
            <select className="input" id="capacity-status" name="status" defaultValue={capacityEdit.operational_status}>
              {['OPEN', 'DEGRADED', 'CLOSED', 'UNKNOWN'].map((status) => <option key={status}>{status}</option>)}
            </select>
            <button className="btn-primary" disabled={action.isPending}>Save Capacity Report</button>
          </form>
        </WorkflowDialog>
      )}
      {renewing && hold && (
        <WorkflowDialog title="Renew Hold" onClose={() => setRenewing(false)}>
          {error && <p className="text-danger-700" role="alert">{error}</p>}
          <form className="space-y-3" onSubmit={(event) => {
            event.preventDefault()
            const eta = Number(new FormData(event.currentTarget).get('eta'))
            run(() => api.renewHold(hold.id, { expected_hold_version: hold.version, latest_eta_minutes: eta }), () => setRenewing(false))
          }}>
            <label className="label" htmlFor="renewal-eta">Updated ETA in minutes</label>
            <input className="input" id="renewal-eta" name="eta" type="number" min={0} required />
            <button className="btn-primary" disabled={action.isPending || !verifiedHold}>Confirm Renewal</button>
          </form>
        </WorkflowDialog>
      )}
      {handover && incident && (
        <WorkflowDialog title="Hospital Handover" onClose={() => setHandover(false)}>
          {error && <p className="text-danger-700" role="alert">{error}</p>}
          <p>Confirm receipt of the synthetic incident. The server records resource accounting once.</p>
          <button className="btn-primary" disabled={action.isPending || stale} onClick={() => run(() => api.handover(incident.id, {
            expected_state_version: incident.state_version, acknowledgement: true,
          }), () => setHandover(false))}>Confirm Handover</button>
        </WorkflowDialog>
      )}
    </div>
  )
}
