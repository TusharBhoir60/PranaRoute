import { Hold, IncidentSnapshot } from '@/api/types'

export function HoldStatus({ hold, stale, now }: { hold?: Hold | null; stale: boolean; now: number }) {
  if (!hold) return <p>No active resource hold shown.</p>
  const expired = Date.parse(hold.expires_at) <= now
  const verified = !stale && !expired && hold.state === 'ACTIVE'
  return (
    <div className={verified && !hold.at_risk ? 'rounded-lg bg-success-50 p-3' : 'rounded-lg bg-warning-50 p-3'}>
      <p className="font-semibold">
        {stale ? 'Last known hold · verification unavailable' : verified
          ? (hold.at_risk ? 'Active hold at risk' : 'Active resource hold')
          : (expired ? 'Hold expired' : `Hold ${hold.state.toLowerCase()}`)}
      </p>
      <p>Expires <time dateTime={hold.expires_at}>{new Date(hold.expires_at).toLocaleTimeString()}</time></p>
    </div>
  )
}

const EVENT_LABELS: Record<string, string> = {
  'incident.created': 'Incident created',
  'intake.confirmed': 'Intake confirmed',
  'incident.en_route': 'Transport started',
  'ranking.updated': 'Ranking updated',
  'request.created': 'Hospital request sent',
  'request.rejected': 'Hospital declined request',
  'request.timed_out': 'Hospital timed out on request',
  'hold.created': 'Resource hold created',
  'hold.updated': 'Resource hold renewed',
  'hold.expired': 'Resource hold expired',
  'hold.released': 'Resource hold released',
  'hold.at_risk': 'Hold flagged at risk',
  'destination.changed': 'Crew confirmed destination',
  'vitals.updated': 'Synthetic vitals recorded',
  'incident.arrived': 'Crew confirmed arrival',
  'incident.handed_over': 'Hospital completed handover',
  'incident.cancelled': 'Incident cancelled',
  'coordination.manual_required': 'Manual coordination required',
}

const REQUEST_CLOSED_LABELS: Record<string, string> = {
  ACCEPTED_HELD: 'Hospital accepted request',
  ACCEPTED_OFFER: 'Hospital offered conditional alternate',
  REJECTED: 'Hospital declined request',
  TIMED_OUT: 'Hospital timed out on request',
  CAPACITY_CONFLICT: 'Hospital capacity conflict',
  CANCELLED: 'Request cancelled',
}

function formatEventLabel(event: IncidentSnapshot['events'][number]): string {
  if (event.event_type === 'request.closed' && typeof event.payload?.state === 'string') {
    return REQUEST_CLOSED_LABELS[event.payload.state] ?? 'Request closed'
  }
  if (event.event_type === 'destination.changed' && event.payload?.forced) {
    return 'Crew confirmed safety diversion'
  }
  return EVENT_LABELS[event.event_type] ?? event.event_type.replace(/[._]/g, ' ')
}

export function IncidentTimeline({ events }: { events: IncidentSnapshot['events'] }) {
  return (
    <section aria-label="Incident event timeline">
      <h3 className="mb-2 font-semibold">Event timeline</h3>
      {events.length === 0 ? <p>No events available.</p> : (
        <ol className="max-h-52 space-y-1 overflow-y-auto text-sm">
          {events.map((event) => (
            <li key={event.sequence} className="flex gap-2">
              <span className="tabular-nums text-gray-500">{event.sequence}</span>
              <span>{formatEventLabel(event)}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
