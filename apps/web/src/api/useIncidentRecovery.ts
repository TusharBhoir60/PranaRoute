import { useCallback, useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type IncidentTransport } from '@/api/client'
import type { IncidentSnapshot } from '@/api/types'

const POLL_INTERVAL = 3000
const HEARTBEAT_INTERVAL = 5000
const HEARTBEAT_DEADLINE = 12000

interface RecoveryState {
  incidentId?: string
  transport: IncidentTransport
  syncTarget: number
  sequence: number
}

export function useIncidentRecovery(incidentId?: string | null, options?: { websocket?: boolean }) {
  const queryClient = useQueryClient()
  const [recovery, setRecovery] = useState<RecoveryState>({ transport: 'idle', syncTarget: 0, sequence: 0 })
  const [browserOffline, setBrowserOffline] = useState(false)
  const syncRequestedRef = useRef(0)
  const [syncCompleted, setSyncCompleted] = useState<{ incidentId?: string; value: number }>({ value: 0 })
  const snapshotErrorRef = useRef(false)
  const transportCallbacksRef = useRef<{ closeForError: () => void; reconnectAfterError: () => void }>()
  const wasSnapshotErrorRef = useRef(false)

  const preview = api.isPreviewMode
  const socketEnabled = !preview && options?.websocket !== false && import.meta.env.VITE_DISABLE_WEBSOCKET !== 'true'
  const snapshotQuery = useQuery({
    queryKey: ['incident-snapshot', incidentId],
    queryFn: async ({ signal }) => {
      const targetAtStart = syncRequestedRef.current
      const data = await api.getSnapshot(incidentId!, signal)
      setSyncCompleted((prev) => ({
        incidentId: incidentId ?? undefined,
        value: prev.incidentId === incidentId ? Math.max(prev.value, targetAtStart) : targetAtStart,
      }))
      return data
    },
    enabled: Boolean(incidentId),
    retry: false,
    staleTime: 0,
    refetchOnMount: 'always',
    refetchInterval: preview ? false : POLL_INTERVAL,
    refetchIntervalInBackground: true,
  })

  snapshotErrorRef.current = snapshotQuery.isError

  const refresh = useCallback(() => {
    if (!incidentId) return Promise.resolve()
    return queryClient.invalidateQueries({ queryKey: ['incident-snapshot', incidentId] })
  }, [incidentId, queryClient])

  useEffect(() => {
    syncRequestedRef.current = 0
    setSyncCompleted({ incidentId: incidentId ?? undefined, value: 0 })
    setBrowserOffline(false)
    wasSnapshotErrorRef.current = false
    if (!incidentId || preview) return

    const queryKey = ['incident-snapshot', incidentId]
    let socket: WebSocket | undefined
    let reconnectTimer: number | undefined
    let attempts = 0
    let lastReply = 0
    let sequence = 0
    let stopped = false
    let currentTransport: IncidentTransport = socketEnabled ? 'connecting' : 'polling'
    let offlineNow = false

    function publish(transport: IncidentTransport, mode: 'none' | 'background' | 'blocking' = 'none') {
      currentTransport = transport
      let nextSyncTarget: number | undefined
      if (mode === 'blocking') {
        nextSyncTarget = ++syncRequestedRef.current
      }
      setRecovery((previous) => ({
        incidentId: incidentId ?? undefined,
        transport,
        syncTarget: nextSyncTarget ?? (previous.incidentId === incidentId ? previous.syncTarget : 0),
        sequence,
      }))
      if (mode !== 'none') void refresh()
    }

    function connect() {
      if (stopped || offlineNow || socket) return
      if (!socketEnabled) {
        publish('polling', 'background')
        return
      }
      if (currentTransport !== 'polling') {
        publish('connecting')
      }
      const url = new URL(`/api/v1/incidents/ws/${incidentId}`, window.location.href)
      url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
      const connection = new WebSocket(url)
      socket = connection
      lastReply = Date.now()
      connection.onmessage = ({ data }) => {
        if (stopped || connection !== socket) return
        let message: { type?: string; incident_id?: string; sequence?: number }
        try {
          message = JSON.parse(data)
        } catch {
          connection.close()
          return
        }
        if (message.type === 'connected' && message.incident_id === incidentId) {
          attempts = 0
          lastReply = Date.now()
          publish('live', 'blocking')
        } else if (message.type === 'pong') {
          lastReply = Date.now()
        } else if (message.type === 'event' && message.incident_id === incidentId) {
          const snapshotSequence = (queryClient.getQueryData<IncidentSnapshot>(queryKey)?.next_sequence ?? 1) - 1
          if (message.sequence === undefined || !Number.isSafeInteger(message.sequence)
            || message.sequence <= Math.max(sequence, snapshotSequence)) return
          sequence = message.sequence
          // Gaps are safe: load the complete snapshot at or beyond the new watermark.
          publish('live', 'blocking')
        }
      }
      connection.onclose = () => {
        if (stopped || connection !== socket) return
        socket = undefined
        const isDown = offlineNow || snapshotErrorRef.current
        const syncMode = isDown ? 'blocking' : currentTransport === 'polling' ? 'none' : 'background'
        publish(isDown ? 'disconnected' : 'polling', syncMode)
        if (!offlineNow) {
          reconnectTimer = window.setTimeout(connect, Math.min(10000, 500 * 2 ** attempts++))
        }
      }
    }

    function offline() {
      offlineNow = true
      setBrowserOffline(true)
      window.clearTimeout(reconnectTimer)
      reconnectTimer = undefined
      const closing = socket
      socket = undefined
      closing?.close()
      publish('disconnected', 'blocking')
    }

    function online() {
      offlineNow = false
      setBrowserOffline(false)
      attempts = 0
      window.clearTimeout(reconnectTimer)
      reconnectTimer = undefined
      void refresh()
      connect()
    }

    transportCallbacksRef.current = {
      closeForError: () => {
        if (stopped) return
        const closing = socket
        socket = undefined
        closing?.close()
        if (currentTransport !== 'disconnected') {
          publish('disconnected', 'none')
        }
      },
      reconnectAfterError: () => {
        if (stopped || offlineNow) return
        attempts = 0
        window.clearTimeout(reconnectTimer)
        reconnectTimer = undefined
        if (!socket) {
          connect()
        }
      },
    }

    const heartbeat = window.setInterval(() => {
      if (!socket) return
      if (Date.now() - lastReply > HEARTBEAT_DEADLINE) {
        socket.close()
      } else if (socket.readyState === WebSocket.OPEN) {
        socket.send('ping')
      }
    }, HEARTBEAT_INTERVAL)
    window.addEventListener('offline', offline)
    window.addEventListener('online', online)
    connect()
    return () => {
      stopped = true
      transportCallbacksRef.current = undefined
      window.clearTimeout(reconnectTimer)
      window.clearInterval(heartbeat)
      socket?.close()
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
    }
  }, [incidentId, preview, queryClient, refresh, socketEnabled])

  useEffect(() => {
    if (!incidentId || preview) return
    if (snapshotQuery.isError) {
      wasSnapshotErrorRef.current = true
      transportCallbacksRef.current?.closeForError()
    } else if (wasSnapshotErrorRef.current && snapshotQuery.isSuccess) {
      wasSnapshotErrorRef.current = false
      transportCallbacksRef.current?.reconnectAfterError()
    }
  }, [incidentId, preview, snapshotQuery.isError, snapshotQuery.isSuccess, snapshotQuery.dataUpdatedAt])

  const current = recovery.incidentId === incidentId ? recovery : undefined
  const status = !incidentId || preview ? 'idle'
    : (snapshotQuery.isError || browserOffline) ? 'disconnected' : current?.transport ?? (socketEnabled ? 'connecting' : 'polling')
  const snapshot = snapshotQuery.data
  const completedValue = syncCompleted.incidentId === incidentId ? syncCompleted.value : 0
  const stale = Boolean(incidentId && !preview && (
    !snapshot || !snapshotQuery.isFetchedAfterMount || status === 'disconnected' || browserOffline
      || completedValue < (current?.syncTarget ?? 0)
      || snapshot.next_sequence <= (current?.sequence ?? 0)
  ))

  useEffect(() => {
    if (!incidentId || preview) return
    api.setIncidentTransport(status)
    return () => api.setIncidentTransport('idle')
  }, [incidentId, preview, status])

  return { snapshot, snapshotReceivedAt: snapshotQuery.dataUpdatedAt, stale, status, refresh }
}
