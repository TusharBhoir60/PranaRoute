import type { PropsWithChildren } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import { useIncidentRecovery } from '@/api/useIncidentRecovery'
import { DEMO_INCIDENTS } from '@/data/fixtures'
import type { IncidentSnapshot } from '@/api/types'

class TestSocket {
  static current: TestSocket
  onmessage?: (event: { data: string }) => void
  onclose?: () => void

  constructor() {
    TestSocket.current = this
  }

  deliver(message: object) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }

  close() {
    this.onclose?.()
  }
}

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it('recovers from a sequence gap and ignores a duplicate committed notification', async () => {
  vi.stubGlobal('WebSocket', TestSocket)
  const incident = DEMO_INCIDENTS[0]
  const snapshot: IncidentSnapshot = {
    incident,
    events: [],
    next_sequence: 2,
    snapshot_at: new Date().toISOString(),
  }
  const load = vi.spyOn(api, 'getSnapshot').mockImplementation(async () => snapshot)
  const queryClient = new QueryClient()
  const { result } = renderHook(() => useIncidentRecovery(incident.id), {
    wrapper: ({ children }: PropsWithChildren) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  })

  await waitFor(() => expect(result.current.snapshot?.next_sequence).toBe(2))
  act(() => TestSocket.current.deliver({ type: 'connected', incident_id: incident.id }))
  await waitFor(() => expect(result.current.status).toBe('live'))

  let finish!: (value: IncidentSnapshot) => void
  load.mockImplementation(() => new Promise((resolve) => { finish = resolve }))
  const calls = load.mock.calls.length
  const notification = { type: 'event', incident_id: incident.id, sequence: 4 }
  act(() => TestSocket.current.deliver(notification))
  await waitFor(() => expect(load).toHaveBeenCalledTimes(calls + 1))
  expect(result.current.stale).toBe(true)

  act(() => TestSocket.current.deliver(notification))
  expect(load).toHaveBeenCalledTimes(calls + 1)
  await act(async () => finish({ ...snapshot, next_sequence: 5 }))
  await waitFor(() => expect(result.current.stale).toBe(false))
  expect(result.current.snapshot?.next_sequence).toBe(5)
})

it('uses snapshot polling cleanly when websocket transport is disabled', async () => {
  const incident = DEMO_INCIDENTS[0]
  const snapshot: IncidentSnapshot = {
    incident,
    events: [],
    next_sequence: 1,
    snapshot_at: new Date().toISOString(),
  }
  vi.spyOn(api, 'getSnapshot').mockResolvedValue(snapshot)
  const queryClient = new QueryClient()
  const { result } = renderHook(() => useIncidentRecovery(incident.id, { websocket: false }), {
    wrapper: ({ children }: PropsWithChildren) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  })

  await waitFor(() => expect(result.current.stale).toBe(false))
  expect(result.current.status).toBe('polling')
  expect(result.current.snapshot?.incident.id).toBe(incident.id)
})
