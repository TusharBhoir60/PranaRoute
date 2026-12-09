import { useEffect, useState } from 'react'
import { AlertTriangle, Info, Wifi, WifiOff } from 'lucide-react'
import { api, type ConnectionMode } from '@/api/client'

function useConnectionState() {
  const [state, setState] = useState(() => api.getConnectionState())
  useEffect(() => api.onConnectionStateChange(setState), [])
  return state
}

export function ConnectionStatusIndicator() {
  const state = useConnectionState()
  if (state.mode === 'preview') {
    return (
      <div className="flex items-center gap-1.5 rounded-lg bg-purple-50 px-3 py-1.5 text-xs text-purple-700">
        <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
        Fixture preview
      </div>
    )
  }

  const disconnected = state.stale || state.incidentTransport === 'disconnected'
  let label = state.connected ? 'API connected' : 'Checking connection'
  if (disconnected) label = 'Disconnected'
  else if (state.incidentTransport === 'live') label = 'WebSocket connected'
  else if (state.incidentTransport === 'polling') label = 'Snapshot polling'
  else if (state.incidentTransport === 'connecting') label = 'Connecting WebSocket'

  const Icon = disconnected ? WifiOff : Wifi
  return (
    <div
      className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${disconnected
        ? 'border-warning-200 bg-warning-50 text-warning-800'
        : 'border-gray-200 bg-gray-50 text-gray-700'}`}
      role="status"
      aria-label="Connection status"
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      {label}
    </div>
  )
}

export function ConnectionModeToggle() {
  if (import.meta.env.VITE_SHOW_MODE_TOGGLE !== 'true') return null

  return (
    <select
      value={api.currentMode}
      onChange={(event) => api.setMode(event.target.value as ConnectionMode)}
      className="rounded border border-gray-300 bg-white px-2 py-1 text-xs"
      aria-label="Connection mode"
    >
      <option value="backend">Backend</option>
      <option value="preview">Fixture preview</option>
    </select>
  )
}

export function StaleDataBanner({ onRefresh }: { onRefresh?: () => void }) {
  const state = useConnectionState()
  if (state.mode === 'preview' || (!state.stale && state.incidentTransport !== 'disconnected')) return null

  return (
    <div className="flex items-center gap-3 border-b border-warning-300 bg-warning-50 px-4 py-2" role="alert">
      <AlertTriangle className="h-5 w-5 shrink-0 text-warning-700" aria-hidden="true" />
      <div className="text-sm text-warning-900">
        <strong>Incident data may be stale.</strong> Waiting for an authoritative snapshot.
      </div>
      {onRefresh && <button onClick={onRefresh} className="btn-ghost btn-sm ml-auto">Refresh</button>}
    </div>
  )
}
