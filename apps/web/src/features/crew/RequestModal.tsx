import { Incident, RankResponse, RequestCreate } from '@/api/types'
import WorkflowDialog from '@/components/WorkflowDialog'

export default function RequestModal({ onClose, incident, rank, onSubmit, isLoading, error }: {
  onClose: () => void
  incident: Incident
  rank: RankResponse
  onSubmit: (data: RequestCreate) => void
  isLoading: boolean
  error?: string
}) {
  const facility = rank.ranked.find((candidate) => candidate.facility_id === incident.destination_facility_id)

  return (
    <WorkflowDialog title="Send Hospital Request" onClose={onClose}>
      {error && <p className="text-danger-700" role="alert">{error}</p>}
      {facility ? (
        <>
          <p>Request staffed resources at <strong>{facility.facility_name}</strong>.</p>
          <p className="text-sm text-gray-600">The hospital has 60 seconds to respond. Transport can continue while the request is pending.</p>
          <button className="btn-primary" disabled={isLoading} onClick={() => onSubmit({
            facility_id: facility.facility_id,
            rank_snapshot_id: rank.rank_snapshot_id,
            expected_state_version: incident.state_version,
            expected_destination_revision: incident.destination_revision,
          })}>Send Request</button>
        </>
      ) : <p>Rank the current destination to obtain a fixture ETA before requesting a hold.</p>}
    </WorkflowDialog>
  )
}
