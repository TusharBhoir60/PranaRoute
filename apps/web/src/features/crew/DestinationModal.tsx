import { useState } from 'react'
import { X, MapPin, Flag, HeartPulse, Clock, AlertTriangle, Radio, Check } from 'lucide-react'
import { Incident, RankResponse, RankedFacility } from '@/api/types'
import { api } from '@/api/client'

const QUALITY_COLORS: Record<string, string> = {
  HIGH: 'bg-green-100 text-green-700',
  MEDIUM: 'bg-yellow-100 text-yellow-700',
  LOW: 'bg-orange-100 text-orange-700',
  UNKNOWN: 'bg-gray-100 text-gray-700',
}

interface DestinationModalProps {
  isOpen: boolean
  onClose: () => void
  incident: Incident
  rankData?: RankResponse
  onSubmit: (data: { facility_id: string; rank_snapshot_id?: string; expected_state_version: number; expected_destination_revision: number }) => void
  isLoading: boolean
}

export default function DestinationModal({ isOpen, onClose, incident, rankData, onSubmit, isLoading }: DestinationModalProps) {
  const [selectedFacility, setSelectedFacility] = useState<RankedFacility | null>(null)
  const [error, setError] = useState('')

  const eligibleFacilities = rankData?.ranked.filter((f) => f.status === 'PRIMARY' || f.status === 'ALTERNATE') || []

  const handleSubmit = async () => {
    if (!selectedFacility) {
      setError('Please select a facility')
      return
    }

    setError('')
    try {
      await onSubmit({
        facility_id: selectedFacility.facility_id,
        rank_snapshot_id: rankData?.rank_snapshot_id,
        expected_state_version: incident.state_version,
        expected_destination_revision: incident.destination_revision,
      })
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Failed to confirm destination')
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="destination-modal-title">
      <div className="w-full max-w-2xl max-h-[90vh] bg-white rounded-xl shadow-xl overflow-hidden flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <h2 id="destination-modal-title" className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <Flag className="w-5 h-5 text-primary-600" />
            Confirm Destination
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

          <div className="mb-4 p-3 rounded-lg bg-warning-50 border border-warning-200">
            <div className="flex items-center gap-2 text-sm text-warning-800">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
              <span><strong>Clinical authority:</strong> Transport proceeds regardless of hospital acceptance. This confirmation sends a time-limited request to the selected hospital.</span>
            </div>
          </div>

          {eligibleFacilities.length === 0 ? (
            <div className="text-center py-8">
              <p className="text-gray-500">No ranked facilities available. Please rank hospitals first.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {eligibleFacilities.map((facility) => (
                <button
                  key={facility.facility_id}
                  onClick={() => setSelectedFacility(facility)}
                  className={`w-full p-4 rounded-lg border-2 text-left transition-all ${
                    selectedFacility?.facility_id === facility.facility_id
                      ? 'border-primary-500 bg-primary-50'
                      : 'border-gray-200 hover:border-gray-300'
                  }`}
                >
                  <div className="flex items-center gap-4">
                    <div className={`relative w-6 h-6 flex-shrink-0`}>
                      <Radio
                        className={`w-5 h-5 ${selectedFacility?.facility_id === facility.facility_id ? 'text-primary-600' : 'text-gray-300'}`}
                        aria-hidden="true"
                      />
                      {selectedFacility?.facility_id === facility.facility_id && (
                        <Check className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-3 h-3 text-white" />
                      )}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-gray-900 truncate">{facility.facility_name}</span>
                        {facility.status === 'PRIMARY' && <span className="badge badge-primary">PRIMARY</span>}
                        {facility.status === 'ALTERNATE' && <span className="badge badge-warning">ALTERNATE</span>}
                      </div>
                      <div className="flex items-center gap-4 text-sm text-gray-600 mt-1">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3.5 h-3.5" />
                          {facility.travel_minutes} min travel
                        </span>
                        {facility.ett_minutes && (
                          <span className="flex items-center gap-1">
                            <HeartPulse className="w-3.5 h-3.5" />
                            ETT: {facility.ett_minutes} min
                          </span>
                        )}
                        <span className={`px-2 py-0.5 rounded text-xs font-medium ${QUALITY_COLORS[facility.data_quality]}`}>
                          {facility.data_quality}
                        </span>
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}

          {selectedFacility && (
            <div className="mt-6 p-4 rounded-lg bg-primary-50 border border-primary-200">
              <h4 className="font-medium text-primary-900 mb-2">Selected: {selectedFacility.facility_name}</h4>
              <p className="text-sm text-primary-700">
                Travel: {selectedFacility.travel_minutes} min •
                {selectedFacility.ett_minutes ? `ETT: ${selectedFacility.ett_minutes} min` : 'No fallback available'}
              </p>
            </div>
          )}
        </div>

        <div className="p-4 border-t border-gray-200 bg-gray-50 flex justify-end gap-3">
          <button onClick={onClose} className="btn-secondary" disabled={isLoading}>
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            className="btn-primary"
            disabled={isLoading || !selectedFacility}
          >
            {isLoading ? 'Confirming...' : 'Confirm Destination'}
          </button>
        </div>
      </div>
    </div>
  )
}