import { RankResponse, RankedFacility } from '@/api/types'

export function RankingResults({ rank }: { rank: RankResponse }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-600">Ranking computed {new Date(rank.computed_at).toLocaleTimeString()} from synthetic fixture routes and readiness observations.</p>
      {rank.ranked.length === 0 && (
        <p role="status" className="rounded-lg bg-warning-50 p-3 text-warning-800">
          No verified destination. Coordinate a clinician-directed stabilization or manual destination with dispatch.
        </p>
      )}
      {rank.ranked.length > 0 && (
        <ul aria-label="Ranked hospitals" className="space-y-2">
          {rank.ranked.map((facility) => <RankingFacility key={facility.facility_id} facility={facility} computedAt={rank.computed_at} />)}
        </ul>
      )}
      {rank.excluded.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer font-medium">Excluded or unavailable facilities ({rank.excluded.length})</summary>
          <ul className="mt-2 space-y-1 text-gray-600">
            {rank.excluded.map((facility) => (
              <li key={facility.facility_id}>{facility.facility_name} · {facility.exclusion_codes.map((code) => code.replace(/_/g, ' ').toLowerCase()).join(', ')}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}

function RankingFacility({ facility, computedAt }: { facility: RankedFacility; computedAt: string }) {
  const observationAge = facility.readiness_observed_at
    ? Math.max(0, Math.round((Date.parse(computedAt) - Date.parse(facility.readiness_observed_at)) / 60000))
    : null
  return (
    <li className="rounded-lg border border-gray-200 p-3 text-sm">
      <p className="font-semibold text-gray-900">{facility.facility_name} · {facility.status.toLowerCase()}</p>
      <p>ETA {facility.travel_minutes} min · ETT {facility.ett_minutes == null ? 'unresolved' : `${facility.ett_minutes} min`}</p>
      <p className="text-gray-600">
        Door {facility.door_minutes} min · Success {facility.success_minutes == null ? '—' : `${facility.success_minutes} min`}
        {' · '}Failure {facility.failure_minutes == null ? 'unresolved' : `${facility.failure_minutes} min`}
      </p>
      <p className="text-gray-600">
        {facility.route_source} route · Observed {new Date(facility.route_observed_at).toLocaleString()}
      </p>
      <p className="text-gray-600">
        Readiness forecast {facility.p_arrival == null ? 'unavailable' : `${Math.round(facility.p_arrival * 100)}%`}
        {' · '}{facility.data_quality.toLowerCase()} observation quality
      </p>
      {facility.readiness_observed_at && (
        <p className="text-gray-600">
          Readiness observed {new Date(facility.readiness_observed_at).toLocaleString()}
          {facility.readiness_source ? ` · ${facility.readiness_source.toLowerCase()}` : ''}
          {observationAge !== null && ` · ${observationAge} min old + ${facility.travel_minutes} min ETA`}
        </p>
      )}
      {facility.failure_minutes == null && <p className="text-warning-800">Backup travel and delay unresolved.</p>}
    </li>
  )
}
