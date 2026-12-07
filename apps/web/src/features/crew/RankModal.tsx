import { useState } from 'react'
import { X, MapPin, Clock, HeartPulse, Flag, AlertTriangle, ChevronDown, ChevronUp } from 'lucide-react'
import { Incident, RankResponse, RankedFacility, ExcludedFacility } from '@/api/types'
import { api } from '@/api/client'

const QUALITY_COLORS: Record<string, string> = {
  HIGH: 'bg-green-100 text-green-700',
  MEDIUM: 'bg-yellow-100 text-yellow-700',
  LOW: 'bg-orange-100 text-orange-700',
  UNKNOWN: 'bg-gray-100 text-gray-700',
}

interface RankModalProps {
  isOpen: boolean
  onClose: () => void
  incident: Incident
  onSubmit: (data: { expected_state_version: number; location_ref: string }) => void
  isLoading: boolean
}

export default function RankModal({ isOpen, onClose, incident, onSubmit, isLoading }: RankModalProps) {
  const [rankData, setRankData] = useState<RankResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [expandedFacility, setExpandedFacility] = useState<string | null>(null)

  const handleRank = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await api.rankHospitals(incident.id, {
        expected_state_version: incident.state_version,
        location_ref: incident.location_ref,
      })
      setRankData(response)
      onSubmit({
        expected_state_version: incident.state_version,
        location_ref: incident.location_ref,
      })
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Failed to rank hospitals')
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="rank-modal-title">
      <div className="w-full max-w-4xl max-h-[90vh] bg-white rounded-xl shadow-xl overflow-hidden flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <h2 id="rank-modal-title" className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <Flag className="w-5 h-5 text-primary-600" />
            Hospital Ranking
          </h2>
          <button onClick={onClose} className="p-1 rounded-lg hover:bg-gray-100" aria-label="Close">
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        <div className="p-4 border-b border-gray-200 bg-gray-50">
          <div className="flex items-center gap-2 text-sm text-gray-600">
            <MapPin className="w-4 h-4" />
            <span>{incident.location_ref}</span>
            <span className="mx-2 text-gray-300">•</span>
            <span>Incident: {incident.id.slice(0, 8)}</span>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-danger-50 text-danger-700 text-sm" role="alert">
              {error}
            </div>
          )}

          {!rankData && !loading ? (
            <div className="text-center py-12">
              <p className="text-gray-500 mb-4">Rank hospitals for this incident to see recommendations</p>
              <button
                onClick={handleRank}
                disabled={isLoading}
                className="btn-primary btn-lg"
              >
                Rank Hospitals
              </button>
            </div>
          ) : (
            <>
              {loading && (
                <div className="flex justify-center py-8">
                  <div className="w-8 h-8 border-3 border-primary-600 border-t-transparent rounded-full animate-spin" />
                </div>
              )}

              {rankData && (
                <div className="space-y-6">
                  {/* Ranked Facilities */}
                  <section aria-labelledby="ranked-heading">
                    <h3 id="ranked-heading" className="text-lg font-semibold text-gray-900 mb-4">
                      Ranked Facilities ({rankData.ranked.length})
                    </h3>
                    <div className="space-y-3">
                      {rankData.ranked.map((facility, index) => (
                        <FacilityRankCard
                          key={facility.facility_id}
                          facility={facility}
                          rank={index + 1}
                          isPrimary={index === 0}
                          expanded={expandedFacility === facility.facility_id}
                          onToggle={() => setExpandedFacility(
                            expandedFacility === facility.facility_id ? null : facility.facility_id
                          )}
                        />
                      ))}
                    </div>
                  </section>

                  {/* Excluded Facilities */}
                  {rankData.excluded.length > 0 && (
                    <section aria-labelledby="excluded-heading">
                      <h3 id="excluded-heading" className="text-lg font-semibold text-gray-900 mb-4">
                        Excluded Facilities ({rankData.excluded.length})
                      </h3>
                      <div className="space-y-2">
                        {rankData.excluded.map((facility) => (
                          <div key={facility.facility_id} className="p-3 rounded-lg bg-gray-50 border border-gray-200">
                            <div className="flex items-center justify-between">
                              <span className="font-medium text-gray-900">{facility.facility_name}</span>
                              <span className="badge badge-danger">Excluded</span>
                            </div>
                            <p className="text-sm text-gray-600 mt-1">
                              {facility.exclusion_codes.map((code) => (
                                <span key={code} className="badge badge-gray mr-1">{code}</span>
                              ))}
                            </p>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {/* Why Card */}
                  {rankData.ranked.length > 0 && (
                    <div className="p-4 rounded-lg bg-primary-50 border border-primary-100">
                      <h4 className="font-medium text-primary-900 mb-2">Why this ranking?</h4>
                      <ul className="text-sm text-primary-700 space-y-1">
                        <li>• Ranked by Expected Treatment Time (ETT) combining travel, door-to-treatment, and fallback risk</li>
                        <li>• Readiness forecast based on report age, source reliability, and historical priors</li>
                        <li>• Failure branch assumes fallback hospital availability (simplification)</li>
                        <li>• Deterministic tie-breaking: ETT → travel time → facility ID</li>
                        <li>• Data quality: HIGH (≤30 min), MEDIUM (30-90 min), LOW (&gt;90 min), UNKNOWN (no report)</li>
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>

        {rankData && (
          <div className="p-4 border-t border-gray-200 bg-gray-50 flex justify-end gap-3">
            <button onClick={onClose} className="btn-secondary" disabled={isLoading}>
              Done
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function FacilityRankCard({
  facility,
  rank,
  isPrimary,
  expanded,
  onToggle,
}: {
  facility: RankedFacility
  rank: number
  isPrimary: boolean
  expanded: boolean
  onToggle: () => void
}) {
  const qualityColor = QUALITY_COLORS[facility.data_quality]

  return (
    <div className={`p-4 rounded-lg border transition-all ${isPrimary ? 'bg-primary-50 border-primary-200' : 'bg-white border-gray-200 hover:border-gray-300'}`}>
      <button
        onClick={onToggle}
        className="w-full flex items-start justify-between text-left"
        aria-expanded={expanded}
      >
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${isPrimary ? 'bg-primary-600 text-white' : 'bg-gray-100 text-gray-600'}`}>
            {rank}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-gray-900 truncate">{facility.facility_name}</span>
              {isPrimary && <span className="badge badge-primary">PRIMARY</span>}
              {!isPrimary && facility.status === 'ALTERNATE' && <span className="badge badge-warning">ALTERNATE</span>}
            </div>
            <div className="flex items-center gap-4 text-sm text-gray-600 mt-1">
              <span className="flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                {facility.travel_minutes} min
              </span>
              {facility.ett_minutes && (
                <span className="flex items-center gap-1">
                  <HeartPulse className="w-3.5 h-3.5" />
                  ETT: {facility.ett_minutes} min
                </span>
              )}
              <span className={`px-2 py-0.5 rounded text-xs font-medium ${qualityColor}`}>
                {facility.data_quality}
              </span>
            </div>
          </div>
        </div>
        <ChevronDown className={`w-5 h-5 text-gray-400 transition-transform ${expanded ? 'rotate-180' : ''}`} />
      </button>

      {expanded && (
        <div className="mt-4 pt-4 border-t border-gray-200 space-y-3">
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-gray-500">Travel Distance</p>
              <p className="font-medium text-gray-900">{(facility.travel_distance_meters / 1000).toFixed(1)} km</p>
            </div>
            <div>
              <p className="text-gray-500">Door-to-Treatment</p>
              <p className="font-medium text-gray-900">{facility.door_minutes} min</p>
            </div>
            <div>
              <p className="text-gray-500">Success Path</p>
              <p className="font-medium text-gray-900">{facility.success_minutes ?? 'N/A'} min</p>
            </div>
            <div>
              <p className="text-gray-500">Failure Path</p>
              <p className="font-medium text-gray-900">{facility.failure_minutes ?? 'Unresolved'} min</p>
            </div>
            {facility.fallback_facility_id && (
              <div className="col-span-2">
                <p className="text-gray-500">Fallback Facility</p>
                <p className="font-medium text-gray-900">{facility.fallback_facility_id.slice(0, 8)}</p>
              </div>
            )}
            <div className="col-span-2">
              <p className="text-gray-500">Route Source</p>
              <p className="font-medium text-gray-900 capitalize">{facility.route_source}</p>
            </div>
          </div>

          <div className="p-3 rounded-lg bg-gray-50">
            <p className="text-xs text-gray-600">
              <strong>Readiness:</strong> {facility.p_arrival ? `${(facility.p_arrival * 100).toFixed(0)}% at arrival` : 'Unknown'}
              {' | '}
              <strong>Source age:</strong> {facility.route_observed_at ? new Date(facility.route_observed_at).toLocaleTimeString() : 'Unknown'}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}