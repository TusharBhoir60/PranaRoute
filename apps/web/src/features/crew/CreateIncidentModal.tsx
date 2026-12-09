import { useState } from 'react'
import { IncidentCreate } from '@/api/types'
import WorkflowDialog from '@/components/WorkflowDialog'

interface CreateIncidentModalProps {
  onClose: () => void
  onSubmit: (data: IncidentCreate) => void
  isLoading: boolean
  userCrewId: string
  userCrewLabel: string
  error?: string
}

export default function CreateIncidentModal({ onClose, onSubmit, isLoading, userCrewId, userCrewLabel, error }: CreateIncidentModalProps) {
  const [location, setLocation] = useState('')

  return (
    <WorkflowDialog title="New Incident" onClose={onClose}>
      <form className="space-y-4" onSubmit={(event) => {
        event.preventDefault()
        onSubmit({ crew_id: userCrewId, location_ref: location.trim() })
      }}>
        <p className="text-sm text-gray-600">Use a synthetic fixture location. Enter intake after creating the incident.</p>
        {error && <p role="alert" className="text-sm text-danger-700">{error}</p>}
        <div>
          <label htmlFor="crew_id" className="label">Assigned crew</label>
          <input id="crew_id" className="input" value={userCrewLabel} readOnly />
        </div>
        <div>
          <label htmlFor="location_ref" className="label">Location</label>
          <input
            id="location_ref"
            className="input"
            placeholder="Andheri Station, Mumbai"
            required
            maxLength={200}
            value={location}
            onChange={(event) => setLocation(event.target.value)}
          />
        </div>
        <button className="btn-primary" disabled={isLoading || !location.trim()}>
          {isLoading ? 'Creating…' : 'Create Incident'}
        </button>
      </form>
    </WorkflowDialog>
  )
}
