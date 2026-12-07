import { MapPin, Clock, AlertTriangle, CheckCircle, XCircle, ChevronRight, HeartPulse, Ambulance, Hospital, Flag } from 'lucide-react'
import { Incident, RankResponse, RankedFacility } from '@/api/types'
import { formatDistanceToNow } from 'date-fns'

interface IncidentCardProps {
  incident: Incident
  rankData?: RankResponse
  onSelect: () => void
  onRank?: () => void
  onDestination?: () => void
  onRequest?: () => void
  selected?: boolean
}

const STATE_CONFIG: Record<Incident['state'], { label: string; color: string; icon: React.ReactNode }> = {
  CREATED: { label: 'Created', color: 'gray', icon: <MapPin className="w-4 h-4" /> },
  EN_ROUTE: { label: 'En Route', color: 'blue', icon: <Ambulance className="w-4 h-4" /> },
  ARRIVED: { label: 'Arrived', color: 'purple', icon: <Hospital className="w-4 h-4" /> },
  HANDED_OVER: { label: 'Handed Over', color: 'green', icon: <CheckCircle className="w-4 h-4" /> },
  CANCELLED: { label: 'Cancelled', color: 'red', icon: <XCircle className="w-4 h-4" /> },
}

const COLOR_CLASSES: Record<string, string> = {
  gray: 'bg-gray-100 text-gray-700',
  blue: 'bg-blue-100 text-blue-700',
  purple: 'bg-purple-100 text-purple-700',
  green: 'bg-green-100 text-green-700',
  red: 'bg-red-100 text-red-700',
}

const QUALITY_COLORS: Record<string, string> = {
  HIGH: 'bg-green-100 text-green-700',
  MEDIUM: 'bg-yellow-100 text-yellow-700',
  LOW: 'bg-orange-100 text-orange-700',
  UNKNOWN: 'bg-gray-100 text-gray-700',
}

export default function IncidentCard({
  incident,
  rankData,
  onSelect,
  onRank,
  onDestination,
  onRequest,
  selected,
}: IncidentCardProps) {
  const stateConfig = STATE_CONFIG[incident.state]
  const colorClass = COLOR_CLASSES[stateConfig.color]

  const primaryFacility = rankData?.ranked.find((f) => f.status === 'PRIMARY')
  const alternateFacilities = rankData?.ranked.filter((f) => f.status === 'ALTERNATE') || []

  const canRank = incident.state === 'CREATED' || incident.state === 'EN_ROUTE'
  const canDestination = incident.state === 'CREATED' || incident.state === 'EN_ROUTE'
  const canRequest = incident.state === 'EN_ROUTE' || incident.state === 'ARRIVED'

  return (
    <article
      className={`card transition-all duration-200 ${selected ? 'ring-2 ring-primary-500' : 'hover:shadow-md'}`}
      onClick={onSelect}
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && onSelect()}
      role="button"
      aria-pressed={selected}
    >
      <div className="card-body space-y-4">
        {/* Header */}
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-2">
            <div className={`p-2 rounded-lg ${colorClass}`}>
              {stateConfig.icon}
            </div>
            <div>
              <h3 className="font-semibold text-gray-900">Incident #{incident.id.slice(0, 8)}</h3>
              <p className="text-sm text-gray-500">
                {formatDistanceToNow(new Date(incident.created_at), { addSuffix: true })}
              </p>
            </div>
          </div>
          <span className={`px-2.5 py-1 rounded-full text-xs font-medium ${colorClass}`}>
            {stateConfig.label}
          </span>
        </div>

        {/* Location */}
        <div className="flex items-center gap-2 text-sm text-gray-600">
          <MapPin className="w-4 h-4 flex-shrink-0" />
          <span className="truncate">{incident.location_ref}</span>
        </div>

        {/* FMC Time */}
        {incident.fmc_at && (
          <div className="flex items-center gap-2 text-sm text-gray-600">
            <Clock className="w-4 h-4 flex-shrink-0" />
            <span>FMC: {new Date(incident.fmc_at).toLocaleTimeString()}</span>
          </div>
        )}

        {/* Ranking Preview */}
        {rankData && primaryFacility && (
          <div className="border-t border-gray-200 pt-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-gray-900">Recommended</span>
              <span className={`px-2 py-0.5 rounded text-xs font-medium ${QUALITY_COLORS[primaryFacility.data_quality]}`}>
                {primaryFacility.data_quality}
              </span>
            </div>

            <div className="p-3 rounded-lg bg-primary-50 border border-primary-100">
              <div className="flex items-center gap-2 mb-2">
                <Flag className="w-4 h-4 text-primary-600" />
                <span className="font-medium text-primary-900">{primaryFacility.facility_name}</span>
              </div>
              <div className="flex items-center gap-4 text-sm text-primary-700">
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  {primaryFacility.travel_minutes} min travel
                </span>
                {primaryFacility.ett_minutes && (
                  <span className="flex items-center gap-1">
                    <HeartPulse className="w-3.5 h-3.5" />
                    ETT: {primaryFacility.ett_minutes} min
                  </span>
                )}
              </div>
            </div>

            {alternateFacilities.length > 0 && (
              <div className="text-sm text-gray-600">
                <span className="font-medium">Alternates:</span>{' '}
                {alternateFacilities.map((f, i) => (
                  <span key={f.facility_id} className={i > 0 ? 'ml-2' : ''}>
                    {f.facility_name} ({f.travel_minutes} min)
                    {i < alternateFacilities.length - 1 ? ',' : ''}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-wrap gap-2 pt-2 border-t border-gray-200">
          {canRank && onRank && (
            <button
              onClick={(e) => { e.stopPropagation(); onRank() }}
              className="btn-secondary btn-sm flex-1 sm:flex-none"
            >
              Rank Hospitals
            </button>
          )}
          {canDestination && onDestination && incident.destination_facility_id && (
            <button
              onClick={(e) => { e.stopPropagation(); onDestination() }}
              className="btn-primary btn-sm flex-1 sm:flex-none"
            >
              Confirm Destination
            </button>
          )}
          {canRequest && onRequest && incident.destination_facility_id && !incident.destination_facility_id?.includes('null') && (
            <button
              onClick={(e) => { e.stopPropagation(); onRequest() }}
              className="btn-outline btn-sm flex-1 sm:flex-none"
            >
              Send Request
            </button>
          )}
        </div>
      </div>
    </article>
  )
}