import { Incident } from '@/api/types'

const STATE_LABELS: Record<Incident['state'], string> = {
  CREATED: 'Created',
  EN_ROUTE: 'En route',
  ARRIVED: 'Arrived',
  HANDED_OVER: 'Handed over',
  CANCELLED: 'Cancelled',
}

export default function IncidentCard({ incident, onSelect, selected }: {
  incident: Incident
  onSelect: () => void
  selected: boolean
}) {
  return (
    <article aria-label={`Incident #${incident.id.slice(0, 8)}`} className={`card space-y-1 p-3 ${selected ? 'ring-2 ring-primary-500' : ''}`}>
      <button className="text-left font-semibold text-primary-800 underline-offset-2 hover:underline"
        onClick={onSelect} aria-pressed={selected}>
        Incident #{incident.id.slice(0, 8)}
      </button>
      <p className="break-words text-sm text-gray-700">{incident.location_ref}</p>
      <p className="text-sm font-medium">{STATE_LABELS[incident.state]}</p>
    </article>
  )
}
