import { useEffect, useState } from 'react'
import type { RequestState } from '@/api/types'

export const REQUEST_LABELS: Record<RequestState, string> = {
  PENDING: 'Pending hospital response',
  ACCEPTED_HELD: 'Accepted by hospital',
  ACCEPTED_OFFER: 'Conditional alternate offer',
  REJECTED: 'Declined by hospital',
  TIMED_OUT: 'Request timed out',
  CANCELLED: 'Request cancelled',
  CAPACITY_CONFLICT: 'Capacity conflict',
}

export function useClock() {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  return now
}

