import { useState } from 'react'
import { X, MapPin, HeartPulse, AlertTriangle } from 'lucide-react'
import { IncidentCreate } from '@/api/types'

interface CreateIncidentModalProps {
  isOpen: boolean
  onClose: () => void
  onSubmit: (data: IncidentCreate) => void
  isLoading: boolean
  userCrewId?: string
  userCrewLabel?: string
}

const PATHWAYS = [
  { code: 'STEMI_SUSPECTED', label: 'Suspected STEMI', description: 'ST-elevation myocardial infarction pathway' },
  { code: 'STROKE_SUSPECTED', label: 'Suspected Stroke', description: 'Acute stroke pathway' },
  { code: 'TRAUMA', label: 'Major Trauma', description: 'Trauma center pathway' },
]

const ACUITY_LEVELS = [
  { code: 'RED', label: 'Red - Critical', description: 'Immediate life threat' },
  { code: 'YELLOW', label: 'Yellow - Urgent', description: 'Serious but stable' },
  { code: 'GREEN', label: 'Green - Non-urgent', description: 'Minor injury/illness' },
]

export default function CreateIncidentModal({ isOpen, onClose, onSubmit, isLoading, userCrewId, userCrewLabel }: CreateIncidentModalProps) {
  const [formData, setFormData] = useState<IncidentCreate>({
    crew_id: userCrewId || '',
    location_ref: '',
    pathway_code: 'STEMI_SUSPECTED',
    acuity_code: 'RED',
  })
  const [errors, setErrors] = useState<Partial<IncidentCreate>>({})

  if (!isOpen) return null

  const validate = () => {
    const newErrors: Partial<IncidentCreate> = {}
    if (!formData.crew_id) newErrors.crew_id = 'Crew is required'
    if (!formData.location_ref.trim()) newErrors.location_ref = 'Location is required'
    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (validate()) {
      onSubmit(formData)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="create-incident-title">
      <div className="w-full max-w-lg bg-white rounded-xl shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <h2 id="create-incident-title" className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <HeartPulse className="w-5 h-5 text-primary-600" />
            New Incident
          </h2>
          <button onClick={onClose} className="p-1 rounded-lg hover:bg-gray-100" aria-label="Close">
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div className="p-3 rounded-lg bg-warning-50 border border-warning-200">
            <div className="flex items-center gap-2 text-sm text-warning-800">
              <AlertTriangle className="w-4 h-4 flex-shrink-0" />
              <span><strong>SYNTHETIC DEMO:</strong> All data is simulated. No real patient information.</span>
            </div>
          </div>

          <div>
            <label htmlFor="crew_id" className="label">Crew</label>
            <select
              id="crew_id"
              value={formData.crew_id}
              onChange={(e) => setFormData({ ...formData, crew_id: e.target.value })}
              className={`input ${errors.crew_id ? 'input-error' : ''}`}
              required
              disabled={isLoading}
            >
              <option value="">Select crew</option>
              {userCrewId && userCrewLabel && (
                <option value={userCrewId}>{userCrewLabel}</option>
              )}
              <option value="crew1-uuid-placeholder">Ambulance 101</option>
              <option value="crew2-uuid-placeholder">Ambulance 102</option>
            </select>
            {errors.crew_id && <p className="mt-1 text-sm text-danger-600">{errors.crew_id}</p>}
          </div>

          <div>
            <label htmlFor="location_ref" className="label">Location <span className="text-danger-500">*</span></label>
            <div className="relative">
              <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                id="location_ref"
                type="text"
                value={formData.location_ref}
                onChange={(e) => setFormData({ ...formData, location_ref: e.target.value })}
                className={`input pl-10 ${errors.location_ref ? 'input-error' : ''}`}
                placeholder="e.g., Andheri Station, Mumbai"
                required
                disabled={isLoading}
              />
            </div>
            {errors.location_ref && <p className="mt-1 text-sm text-danger-600">{errors.location_ref}</p>}
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="pathway_code" className="label">Clinical Pathway</label>
              <select
                id="pathway_code"
                value={formData.pathway_code}
                onChange={(e) => setFormData({ ...formData, pathway_code: e.target.value })}
                className="input"
                disabled={isLoading}
              >
                {PATHWAYS.map((p) => (
                  <option key={p.code} value={p.code}>{p.label}</option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="acuity_code" className="label">Acuity</label>
              <select
                id="acuity_code"
                value={formData.acuity_code}
                onChange={(e) => setFormData({ ...formData, acuity_code: e.target.value })}
                className="input"
                disabled={isLoading}
              >
                {ACUITY_LEVELS.map((a) => (
                  <option key={a.code} value={a.code}>{a.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary flex-1" disabled={isLoading}>
              Cancel
            </button>
            <button type="submit" className="btn-primary flex-1" disabled={isLoading}>
              {isLoading ? 'Creating...' : 'Create Incident'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}