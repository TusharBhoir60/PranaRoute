import { useState } from 'react'
import { X, MapPin, Flag, Clock, AlertTriangle, AlertCircle, Send, Loader2 } from 'lucide-react'
import { Incident, RankResponse } from '@/api/types'
import { api } from '@/api/client'

interface RequestModalProps {
  isOpen: boolean
  onClose: () => void
  incident: Incident
  rankData?: RankResponse
  onSubmit: (data: { facility_id: string; expected_state_version: number; expected_destination_revision: number; rank_snapshot_id: string }) => void
  isLoading: boolean
}

export default function RequestModal({ isOpen, onClose, incident, rankData, onSubmit, isLoading }: RequestModalProps) {
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const primaryFacility = rankData?.ranked.find((f) => f.status === 'PRIMARY')

  const handleSubmit = async () => {
    if (!primaryFacility) {
      setError('No primary facility selected')
      return
    }

    if (!rankData?.rank_snapshot_id) {
      setError('Rank snapshot not available')
      return
    }

    setSubmitting(true)
    setError('')
    try {
      await onSubmit({
        facility_id: primaryFacility.facility_id,
        expected_state_version: incident.state_version,
        expected_destination_revision: incident.destination_revision,
        rank_snapshot_id: rankData.rank_snapshot_id,
      })
    } catch (err: any) {
      setError(err.response?.data?.error?.message || 'Failed to send request')
    } finally {
      setSubmitting(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="request-modal-title">
      <div className="w-full max-w-md bg-white rounded-xl shadow-xl overflow-hidden flex flex-col" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <h2 id="request-modal-title" className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <Send className="w-5 h-5 text-primary-600" />
            Send Hospital Request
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

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-danger-50 text-danger-700 text-sm flex items-center gap-2" role="alert">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              {error}
            </div>
          )}

          <div className="p-3 rounded-lg bg-warning-50 border border-warning-200">
            <div className="flex items-center gap-2 text-sm text-warning-800">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
              <span><strong>60-second window:</strong> Hospital has 60 seconds to accept. Transport continues regardless of response.</span>
            </div>
          </div>

          {primaryFacility ? (
            <div className="p-4 rounded-lg bg-primary-50 border border-primary-200">
              <h4 className="font-medium text-primary-900 mb-2">Request will be sent to:</h4>
              <p className="font-semibold text-primary-800">{primaryFacility.facility_name}</p>
              <p className="text-sm text-primary-700 mt-1">
                Travel: {primaryFacility.travel_minutes} min •
                {primaryFacility.ett_minutes ? `ETT: ${primaryFacility.ett_minutes} min` : 'No fallback'}
              </p>
            </div>
          ) : (
            <div className="p-4 rounded-lg bg-gray-50 border border-gray-200 text-center text-gray-500">
              No destination confirmed. Please confirm destination first.
            </div>
          )}

          <div className="p-4 rounded-lg bg-blue-50 border border-blue-200">
            <h4 className="font-medium text-blue-900 mb-2">Resource Bundle (auto-derived):</h4>
            <ul className="text-sm text-blue-700 space-y-1">
              <li>• Cath Lab Slot: 1</li>
              <li>• Monitored Bed: 1</li>
              <li>• Receiving Bay: 1</li>
            </ul>
            <p className="text-xs text-blue-600 mt-2">Quantities determined by clinical pathway on server</p>
          </div>

          <div className="p-3 rounded-lg bg-gray-50 border border-gray-200 text-sm text-gray-600">
            <p><strong>Request expires:</strong> 60 seconds from send</p>
            <p><strong>Hold duration:</strong> max(20 min, ETA + 10 min)</p>
            <p><strong>Idempotency:</strong> Automatic retry-safe</p>
          </div>
        </div>

        <div className="p-4 border-t border-gray-200 bg-gray-50 flex justify-end gap-3">
          <button onClick={onClose} className="btn-secondary" disabled={submitting || isLoading}>
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            className="btn-primary"
            disabled={submitting || isLoading || !primaryFacility}
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
                Sending...
              </>
            ) : (
              'Send Request'
            )}
          </button>
        </div>
      </div>
    </div>
  )
}