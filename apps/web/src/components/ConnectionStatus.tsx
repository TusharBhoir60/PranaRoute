import { useEffect, useState } from 'react'
import { Wifi, WifiOff, AlertTriangle, Info } from 'lucide-react'
import { api, ConnectionState, ConnectionMode } from '@/api/client'

/**
 * Connection status indicator for the UI.
 * Shows backend connectivity, preview mode, and stale data warnings.
 */
export function ConnectionStatusIndicator() {
  const [state, setState] = useState<ConnectionState>(api.getConnectionState())

  useEffect(() => {
    const unsubscribe = api.onConnectionStateChange(setState)
    return unsubscribe
  }, [])

  if (state.mode === 'preview') {
    return (
      <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-purple-50 text-purple-700 border border-purple-200" title="Preview mode - using local fixtures">
        <Info className="w-4 h-4 flex-shrink-0" />
        <span className="text-xs font-medium">Preview Mode</span>
        <span className="text-xs text-purple-500">(fixtures)</span>
      </div>
    )
  }

  if (!state.connected && state.error) {
    const isStale = state.stale
    const isNetworkError = state.error.isNetworkError
    const isAuthError = state.error.isAuthError

    return (
      <div
        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border ${
          isStale
            ? 'bg-warning-50 text-warning-700 border-warning-200'
            : isAuthError
            ? 'bg-danger-50 text-danger-700 border-danger-200'
            : 'bg-gray-50 text-gray-700 border-gray-200'
        }`}
        title={state.error.message}
      >
        {isStale ? (
          <>
            <AlertTriangle className="w-4 h-4 flex-shrink-0 animate-pulse" />
            <span className="text-xs font-medium">Stale Data</span>
          </>
        ) : isNetworkError ? (
          <>
            <WifiOff className="w-4 h-4 flex-shrink-0" />
            <span className="text-xs font-medium">Disconnected</span>
          </>
        ) : isAuthError ? (
          <>
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            <span className="text-xs font-medium">Auth Error</span>
          </>
        ) : (
          <>
            <WifiOff className="w-4 h-4 flex-shrink-0" />
            <span className="text-xs font-medium">Offline</span>
          </>
        )}
        {state.lastSync && (
          <span className="text-xs text-gray-500">
            Last sync: {state.lastSync.toLocaleTimeString()}
          </span>
        )}
      </div>
    )
  }

  if (!state.connected) {
    return (
      <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-50 text-gray-700 border border-gray-200" title="Connecting...">
        <Wifi className="w-4 h-4 flex-shrink-0 animate-spin" />
        <span className="text-xs font-medium">Connecting...</span>
      </div>
    )
  }

  return (
    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-green-50 text-green-700 border border-green-200" title="Connected to backend">
      <Wifi className="w-4 h-4 flex-shrink-0" />
      <span className="text-xs font-medium">Connected</span>
      {state.lastSync && (
        <span className="text-xs text-green-500">
          {state.lastSync.toLocaleTimeString()}
        </span>
      )}
    </div>
  )
}

/**
 * Mode toggle for switching between backend and preview mode.
 * Only shown in development or when explicitly enabled.
 */
export function ConnectionModeToggle() {
  const [mode, setMode] = useState<ConnectionMode>(api.currentMode)

  useEffect(() => {
    const unsubscribe = api.onConnectionStateChange((state) => {
      setMode(state.mode)
    })
    return unsubscribe
  }, [])

  const handleModeChange = (newMode: ConnectionMode) => {
    api.setMode(newMode)
  }

  // Only show in development or when explicitly enabled
  if (import.meta.env.PROD && import.meta.env.VITE_SHOW_MODE_TOGGLE !== 'true') {
    return null
  }

  return (
    <div className="flex items-center gap-2 px-2 py-1 rounded-lg bg-gray-100 border border-gray-200">
      <span className="text-xs text-gray-500">Mode:</span>
      <select
        value={mode}
        onChange={(e) => handleModeChange(e.target.value as ConnectionMode)}
        className="text-xs px-2 py-1 rounded border border-gray-300 bg-white focus:outline-none focus:ring-1 focus:ring-primary-500"
        aria-label="Connection mode"
      >
        <option value="backend">Backend</option>
        <option value="preview">Preview (Fixtures)</option>
      </select>
    </div>
  )
}

/**
 * Banner shown when data is stale (disconnected/reconnected).
 * Prompts user to refresh or acknowledges recovery.
 */
export function StaleDataBanner({ onRefresh, onDismiss }: { onRefresh?: () => void; onDismiss?: () => void }) {
  const [state, setState] = useState<ConnectionState>(api.getConnectionState())
  const [dismissed, setDismissed] = useState(false)

  useEffect(() => {
    const unsubscribe = api.onConnectionStateChange(setState)
    return unsubscribe
  }, [])

  // Don't show if dismissed, in preview mode, or not stale
  if (dismissed || state.mode === 'preview' || !state.stale) {
    return null
  }

  return (
    <div
      className="fixed bottom-4 right-4 z-50 flex items-center gap-3 px-4 py-3 rounded-lg bg-warning-100 border border-warning-300 shadow-lg animate-slide-in"
      role="alert"
      aria-live="polite"
    >
      <AlertTriangle className="w-5 h-5 text-warning-700 flex-shrink-0" />
      <div className="flex flex-col">
        <span className="text-sm font-medium text-warning-900">Data may be stale</span>
        <span className="text-xs text-warning-700">
          Reconnected after disconnect. Click to refresh.
        </span>
      </div>
      <div className="flex items-center gap-2 ml-2">
        {onRefresh && (
          <button
            onClick={() => {
              onRefresh()
              setDismissed(true)
            }}
            className="btn-sm btn-warning"
          >
            Refresh
          </button>
        )}
        {onDismiss && (
          <button onClick={() => { onDismiss(); setDismissed(true) }} className="text-warning-700 hover:text-warning-900 text-sm">
            Dismiss
          </button>
        )}
      </div>
    </div>
  )
}