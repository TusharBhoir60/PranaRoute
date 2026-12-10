import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Ambulance, Building2, Radio, Users } from 'lucide-react'
import { api } from '@/api/client'
import type { DemoOptionsResponse, PublicDemoRole } from '@/api/types'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuthStore } from '@/features/auth/store'

const ROLE_META: Record<PublicDemoRole, { label: string; summary: string }> = {
  CREW: {
    label: 'Crew',
    summary: 'Intake, hospital ranking, destination authority & vitals',
  },
  HOSPITAL: {
    label: 'Hospital',
    summary: 'Incoming requests, capacity holds & handover',
  },
  DISPATCH: {
    label: 'Dispatcher',
    summary: 'Workspace incidents, status overview & coordination',
  },
}

const ROLE_ICON: Record<PublicDemoRole, React.ReactNode> = {
  CREW: <Ambulance className="w-4 h-4 text-primary-700" />,
  HOSPITAL: <Building2 className="w-4 h-4 text-primary-700" />,
  DISPATCH: <Radio className="w-4 h-4 text-primary-700" />,
}

function defaultRouteForRole(role: string): string {
  switch (role) {
    case 'DISPATCH':
      return '/dispatch'
    case 'HOSPITAL':
      return '/hospital'
    default:
      return '/crew'
  }
}

export default function PublicDemoPanel() {
  const loginUser = useAuthStore((state) => state.login)
  const navigate = useNavigate()

  const [options, setOptions] = useState<DemoOptionsResponse | null>(null)
  const [optionsError, setOptionsError] = useState('')
  const [reloadNonce, setReloadNonce] = useState(0)

  const [mode, setMode] = useState<'create' | 'join'>('create')
  const [selectedRole, setSelectedRole] = useState<PublicDemoRole>('CREW')
  const [crewLabel, setCrewLabel] = useState('Ambulance 101')
  const [facilityKey, setFacilityKey] = useState('HOSP_001')
  const [workspaceCode, setWorkspaceCode] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const abort = new AbortController()
    setOptionsError('')
    api.getDemoOptions(abort.signal)
      .then((data) => {
        if (abort.signal.aborted) return
        setOptions(data)
        if (data.crews.length > 0) setCrewLabel((prev) => (data.crews.includes(prev) ? prev : data.crews[0]))
        if (data.facilities.length > 0) {
          setFacilityKey((prev) =>
            data.facilities.some((f) => f.fixture_key === prev) ? prev : data.facilities[0].fixture_key,
          )
        }
      })
      .catch(() => {
        if (!abort.signal.aborted) {
          setOptionsError('Interactive demo options could not be loaded right now.')
        }
      })
    return () => abort.abort()
  }, [reloadNonce])

  const ttlMinutes = options ? Math.round(options.workspace_ttl_seconds / 60) : 120
  const allowedRoles: PublicDemoRole[] = options
    ? options.roles.filter((r): r is PublicDemoRole => r === 'CREW' || r === 'DISPATCH' || r === 'HOSPITAL')
    : ['CREW', 'HOSPITAL', 'DISPATCH']

  const handleStart = async (event: React.FormEvent) => {
    event.preventDefault()
    setError('')
    const trimmedCode = workspaceCode.trim()
    if (mode === 'join' && !trimmedCode) {
      setError('Enter the shared workspace code provided by your coordinator or teammate.')
      return
    }

    setLoading(true)
    try {
      const response = await api.startDemoSession({
        role: selectedRole,
        workspace_code: mode === 'join' ? trimmedCode : undefined,
        facility_fixture_key: selectedRole === 'HOSPITAL' ? facilityKey : undefined,
        crew_label: selectedRole === 'CREW' ? crewLabel : undefined,
      })
      loginUser(response.user)
      navigate(defaultRouteForRole(response.user.role))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start public demo session')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section aria-label="Public interactive demo" className="card border-primary-200">
      <div className="card-header bg-primary-50/70">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-gray-900">Public Interactive Demo</h2>
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary-100 text-primary-800 text-xs font-medium">
            <Users className="w-3.5 h-3.5" />
            No password required
          </span>
        </div>
        <p className="text-xs text-gray-600 mt-1">
          Enter an isolated synthetic workspace ({ttlMinutes} min lifetime) as Crew, Hospital, or Dispatcher. Admin privileges are never granted to public sessions.
        </p>
      </div>

      <div className="card-body">
        {options && !options.enabled ? (
          <p className="text-sm text-gray-600">Public self-service demo entry is currently disabled on this server.</p>
        ) : (
          <form onSubmit={handleStart} className="space-y-4">
            {optionsError && (
              <div className="p-2.5 rounded-lg bg-warning-50 text-warning-800 text-xs flex items-center justify-between gap-2" role="status">
                <span>{optionsError}</span>
                <button
                  type="button"
                  onClick={() => setReloadNonce((n) => n + 1)}
                  className="underline font-medium shrink-0"
                >
                  Retry
                </button>
              </div>
            )}

            {error && (
              <div className="p-3 rounded-lg bg-danger-50 text-danger-700 text-sm" role="alert">
                {error}
              </div>
            )}

            <div className="grid grid-cols-2 gap-2" role="group" aria-label="Workspace mode">
              <button
                type="button"
                aria-pressed={mode === 'create'}
                onClick={() => { setMode('create'); setError('') }}
                disabled={loading}
                className={mode === 'create' ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'}
              >
                Start New Workspace
              </button>
              <button
                type="button"
                aria-pressed={mode === 'join'}
                onClick={() => { setMode('join'); setError('') }}
                disabled={loading}
                className={mode === 'join' ? 'btn-primary btn-sm' : 'btn-secondary btn-sm'}
              >
                Join Shared Workspace
              </button>
            </div>

            {mode === 'join' && (
              <div>
                <label htmlFor="demo_workspace_code" className="label">Shared workspace code</label>
                <input
                  id="demo_workspace_code"
                  type="text"
                  value={workspaceCode}
                  onChange={(e) => setWorkspaceCode(e.target.value)}
                  className="input font-mono uppercase tracking-wider"
                  placeholder="XXXX-XXXX-XXXX"
                  maxLength={32}
                  required
                  disabled={loading}
                />
                <p className="text-xs text-gray-500 mt-1">
                  Joins the same isolated incidents, hospitals, holds, and events without exposing other visitors.
                </p>
              </div>
            )}

            <fieldset className="space-y-2">
              <legend className="label">Choose demo role</legend>
              <div className="grid gap-2">
                {(['CREW', 'HOSPITAL', 'DISPATCH'] as PublicDemoRole[])
                  .filter((role) => allowedRoles.includes(role))
                  .map((role) => {
                    const selected = selectedRole === role
                    return (
                      <button
                        key={role}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => { setSelectedRole(role); setError('') }}
                        disabled={loading}
                        className={`flex items-start gap-3 rounded-lg border p-2.5 text-left transition-colors ${
                          selected
                            ? 'border-primary-600 bg-primary-50/70'
                            : 'border-gray-200 bg-white hover:bg-gray-50'
                        }`}
                      >
                        <div className="w-8 h-8 rounded-lg bg-primary-100 flex items-center justify-center shrink-0 mt-0.5">
                          {ROLE_ICON[role]}
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-gray-900">{ROLE_META[role].label}</p>
                          <p className="text-xs text-gray-600">{ROLE_META[role].summary}</p>
                        </div>
                      </button>
                    )
                  })}
              </div>
            </fieldset>

            {selectedRole === 'CREW' && (
              <div>
                <label htmlFor="demo_crew_label" className="label">Ambulance unit</label>
                <select
                  id="demo_crew_label"
                  value={crewLabel}
                  onChange={(e) => setCrewLabel(e.target.value)}
                  className="input"
                  disabled={loading}
                >
                  {(options?.crews ?? ['Ambulance 101', 'Ambulance 102']).map((label) => (
                    <option key={label} value={label}>{label}</option>
                  ))}
                </select>
              </div>
            )}

            {selectedRole === 'HOSPITAL' && (
              <div>
                <label htmlFor="demo_facility_key" className="label">Hospital facility</label>
                <select
                  id="demo_facility_key"
                  value={facilityKey}
                  onChange={(e) => setFacilityKey(e.target.value)}
                  className="input"
                  disabled={loading}
                >
                  {(options?.facilities ?? [{ fixture_key: 'HOSP_001', display_name: 'City Cardiac Center' }]).map((fac) => (
                    <option key={fac.fixture_key} value={fac.fixture_key}>
                      {fac.display_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <button
              type="submit"
              className="btn-primary w-full btn-lg"
              disabled={loading || options === null || !options.enabled}
            >
              {loading ? <LoadingSpinner size="sm" /> : mode === 'join' ? 'Join Demo Workspace' : 'Start Public Demo'}
            </button>
          </form>
        )}
      </div>
    </section>
  )
}
