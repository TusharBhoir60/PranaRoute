import { useCallback, useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type IncidentTransport } from '@/api/client'
import type { IncidentSnapshot } from '@/api/types'

const POLL_INTERVAL = 4000
const HEARTBEAT_INTERVAL = 5000
const HEARTBEAT_DEADLINE = 12000

interface RecoveryState {
  incidentId?: string
  transport: IncidentTransport
  refreshAfter: number
  sequence: number
}

export function useIncidentRecovery(incidentId?: string | null, options?: { websocket?: boolean }) {
  const queryClient = useQueryClient()
  const [recovery, setRecovery] = useState<RecoveryState>({ transport: 'idle', refreshAfter: 0, sequence: 0 })
  const preview = api.isPreviewMode
  const socketEnabled = !preview && options?.websocket !== false && import.meta.env.VITE_DISABLE_WEBSOCKET !== 'true'
  const snapshotQuery = useQuery({
    queryKey: ['incident-snapshot', incidentId],
    queryFn: ({ signal }) => api.getSnapshot(incidentId!, signal),
    enabled: Boolean(incidentId),
    retry: false,
    staleTime: 0,
    refetchOnMount: 'always',
    refetchInterval: preview ? false : POLL_INTERVAL,
    refetchIntervalInBackground: true,
  })

  const refresh = useCallback(() => {
    if (!incidentId) return Promise.resolve()
    return queryClient.invalidateQueries({ queryKey: ['incident-snapshot', incidentId] })
  }, [incidentId, queryClient])

  useEffect(() => {
    if (!incidentId || preview) return
    const queryKey = ['incident-snapshot', incidentId]
    let socket: WebSocket | undefined
    let reconnectTimer: number | undefined
    let attempts = 0
    let lastReply = 0
    let sequence = 0
    let stopped = false

    function publish(transport: IncidentTransport, needsSnapshot = false) {
      setRecovery((previous) => ({
        incidentId: incidentId ?? undefined,
        transport,
        refreshAfter: needsSnapshot ? Date.now() : previous.incidentId === incidentId ? previous.refreshAfter : 0,
        sequence,
      }))
      if (needsSnapshot) void refresh()
    }

    function connect() {
      if (stopped || !navigator.onLine || socket) return
      if (!socketEnabled) {
        publish('polling', true)
        return
      }
      publish('connecting')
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
          publish('live', true)
        } else if (message.type === 'pong') {
          lastReply = Date.now()
        } else if (message.type === 'event' && message.incident_id === incidentId) {
          const snapshotSequence = (queryClient.getQueryData<IncidentSnapshot>(queryKey)?.next_sequence ?? 1) - 1
          if (message.sequence === undefined || !Number.isSafeInteger(message.sequence)
            || message.sequence <= Math.max(sequence, snapshotSequence)) return
          sequence = message.sequence
          // Gaps are safe: load the complete snapshot at or beyond the new watermark.
          publish('live', true)
        }
      }
      connection.onclose = () => {
        if (stopped || connection !== socket) return
        socket = undefined
        publish(navigator.onLine ? 'polling' : 'disconnected', true)
        if (navigator.onLine) {
          reconnectTimer = window.setTimeout(connect, Math.min(10000, 500 * 2 ** attempts++))
        }
      }
    }

    function offline() {
      window.clearTimeout(reconnectTimer)
      const closing = socket
      socket = undefined
      closing?.close()
      publish('disconnected', true)
    }

    function online() {
      void refresh()
      connect()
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
    if (navigator.onLine) connect()
    else offline()
    return () => {
      stopped = true
      window.clearTimeout(reconnectTimer)
      window.clearInterval(heartbeat)
      socket?.close()
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
    }
  }, [incidentId, preview, queryClient, refresh, socketEnabled])

  const current = recovery.incidentId === incidentId ? recovery : undefined
  const status = !incidentId || preview ? 'idle'
    : snapshotQuery.isError ? 'disconnected' : current?.transport ?? (socketEnabled ? 'connecting' : 'polling')
  const snapshot = snapshotQuery.data
  const stale = Boolean(incidentId && !preview && (
    !snapshot || !snapshotQuery.isFetchedAfterMount || status === 'disconnected' || !navigator.onLine
      || snapshotQuery.dataUpdatedAt <= (current?.refreshAfter ?? 0)
      || snapshot.next_sequence <= (current?.sequence ?? 0)
  ))

  useEffect(() => {
    if (!incidentId || preview) return
    api.setIncidentTransport(status)
    return () => api.setIncidentTransport('idle')
  }, [incidentId, preview, status])

  return { snapshot, snapshotReceivedAt: snapshotQuery.dataUpdatedAt, stale, status, refresh }
}
