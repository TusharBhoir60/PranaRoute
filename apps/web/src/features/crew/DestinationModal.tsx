import { useState } from 'react'
import { Incident, IncidentDestinationRequest, RankResponse } from '@/api/types'
import WorkflowDialog from '@/components/WorkflowDialog'
import { RankingResults } from './RankModal'

interface DestinationModalProps {
  onClose: () => void
  incident: Incident
  rank: RankResponse
  onSubmit: (data: IncidentDestinationRequest) => void
  isLoading: boolean
  error?: string
}

export default function DestinationModal({ onClose, incident, rank, onSubmit, isLoading, error }: DestinationModalProps) {
  const [facility, setFacility] = useState('')
  const eligible = rank.ranked.filter((candidate) => candidate.status !== 'EXCLUDED')
  return (
    <WorkflowDialog title="Confirm Destination" onClose={onClose}>
      <p className="text-sm text-gray-600">Crew chooses the destination. Transport may proceed before hospital acceptance.</p>
      {error && <p className="text-danger-700" role="alert">{error}</p>}
      <RankingResults rank={rank} />
      {eligible.length > 0 && (
        <form className="space-y-3" onSubmit={(event) => {
          event.preventDefault()
          onSubmit({
            facility_id: facility,
            rank_snapshot_id: rank.rank_snapshot_id,
            expected_state_version: incident.state_version,
            expected_destination_revision: incident.destination_revision,
          })
        }}>
          <label className="label" htmlFor="destination-facility">Destination hospital</label>
          <select className="input" id="destination-facility" value={facility} onChange={(event) => setFacility(event.target.value)} required>
            <option value="">Select a hospital</option>
            {eligible.map((candidate) => <option key={candidate.facility_id} value={candidate.facility_id}>{candidate.facility_name}</option>)}
          </select>
          <button className="btn-primary" disabled={isLoading || !facility}>Confirm Destination</button>
        </form>
      )}
    </WorkflowDialog>
  )
}
