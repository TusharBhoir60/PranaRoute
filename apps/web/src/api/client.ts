import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios'
import { DEMO_INCIDENTS, DEMO_HOSPITALS, DEMO_RANKED, DEMO_EXCLUDED, DEMO_USER } from '@/data/fixtures'
import { Incident, RankResponse, EventsListResponse, IncidentEvent } from '@/api/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000'

/**
 * Connection mode for the API client.
 * - 'backend': Normal operation against real backend (default). Never falls back to fixtures.
 * - 'preview': Explicit fixture preview mode for demos. Uses fixtures for all operations.
 */
export type ConnectionMode = 'backend' | 'preview'

/**
 * Determines initial connection mode from environment.
 * Defaults to 'backend' - fixture preview must be explicitly enabled.
 */
function getInitialMode(): ConnectionMode {
  // Only use preview mode if explicitly set via env var
  if (import.meta.env.VITE_FIXTURE_PREVIEW === 'true') {
    return 'preview'
  }
  return 'backend'
}

/**
 * API Error with additional context for UI handling.
 */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number | null,
    public readonly code: string | null,
    public readonly details: unknown = null
  ) {
    super(message)
    this.name = 'ApiError'
  }

  static fromAxiosError(error: AxiosError): ApiError {
    const status = error.response?.status ?? null
    const data = error.response?.data as { code?: string; detail?: string; message?: string } | undefined
    const code = data?.code ?? null
    const message = data?.detail ?? data?.message ?? error.message ?? 'Unknown error'
    return new ApiError(message, status, code, data)
  }

  /** True if the error indicates a stale/disconnected state that requires recovery */
  get isStale(): boolean {
    return this.status === 409 || this.status === 410 || this.code === 'STALE_VERSION' || this.code === 'EXPIRED'
  }

  /** True if the error is a capacity conflict (expected, not a bug) */
  get isCapacityConflict(): boolean {
    return this.status === 409 && this.code === 'CAPACITY_CONFLICT'
  }

  /** True if the error is an authorization failure */
  get isAuthError(): boolean {
    return this.status === 401 || this.status === 403
  }

  /** True if the error is a network/connection failure */
  get isNetworkError(): boolean {
    return this.status === null || this.code === 'ECONNREFUSED' || this.code === 'NETWORK_ERROR'
  }
}

/**
 * Connection state for UI indicators.
 */
export interface ConnectionState {
  mode: ConnectionMode
  connected: boolean
  lastSync: Date | null
  stale: boolean
  error: ApiError | null
}

/**
 * API Client with explicit connection mode and proper error handling.
 * 
 * In 'backend' mode (default):
 * - All requests go to the real backend
 * - Errors are ALWAYS propagated, never silently converted to fixture responses
 * - Connection state tracks staleness for UI indicators
 * 
 * In 'preview' mode (explicit opt-in):
 * - All operations use local fixtures
 * - Useful for demos without a running backend
 * - Clearly marked as demo data
 */
export class ApiClient {
  private client: AxiosInstance
  private csrfToken: string | null = null
  private accessToken: string | null = null
  private mode: ConnectionMode
  private connectionState: ConnectionState
  private stateListeners: Set<(state: ConnectionState) => void> = new Set()

  constructor(initialMode?: ConnectionMode) {
    this.mode = initialMode ?? getInitialMode()
    this.connectionState = {
      mode: this.mode,
      connected: false,
      lastSync: null,
      stale: false,
      error: null,
    }

    this.client = axios.create({
      baseURL: API_BASE_URL,
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 10000,
    })

    // Request interceptor for idempotency key, CSRF, and Authorization
    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      if (['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['Idempotency-Key'] = crypto.randomUUID()
      }
      if (this.csrfToken && ['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['X-CSRF-Token'] = this.csrfToken
      }
      if (this.accessToken) {
        config.headers['Authorization'] = `Bearer ${this.accessToken}`
        console.debug('[API] Adding Authorization header:', this.accessToken.substring(0, 20) + '...')
      } else {
        console.debug('[API] No access token available for request to', config.url)
      }
      return config
    })

    // Response interceptor - track connection state, propagate errors in backend mode
    this.client.interceptors.response.use(
      (response) => {
        this.updateConnectionState({ connected: true, lastSync: new Date(), stale: false, error: null })
        return response
      },
      async (error: AxiosError) => {
        const apiError = ApiError.fromAxiosError(error)
        this.updateConnectionState({
          connected: false,
          stale: apiError.isStale,
          error: apiError,
        })
        // In backend mode, ALWAYS propagate the error
        // In preview mode, fall back to fixtures for GET requests only
        if (this.mode === 'preview' && error.config?.method === 'get') {
          console.warn('[Preview Mode] API unavailable, using fixtures:', error.message)
          return this.handlePreviewRequest(error.config as InternalAxiosRequestConfig)
        }
        return Promise.reject(apiError)
      }
    )
  }

  private updateConnectionState(partial: Partial<ConnectionState>) {
    this.connectionState = { ...this.connectionState, ...partial }
    this.notifyListeners()
  }

  private notifyListeners() {
    this.stateListeners.forEach((listener) => listener(this.connectionState))
  }

  /** Subscribe to connection state changes for UI indicators */
  onConnectionStateChange(listener: (state: ConnectionState) => void): () => void {
    this.stateListeners.add(listener)
    return () => this.stateListeners.delete(listener)
  }

  /** Get current connection state */
  getConnectionState(): ConnectionState {
    return { ...this.connectionState }
  }

  /** Switch connection mode at runtime (e.g., user toggles preview) */
  setMode(mode: ConnectionMode) {
    this.mode = mode
    this.updateConnectionState({ mode })
  }

  /** Current connection mode */
  get currentMode(): ConnectionMode {
    return this.mode
  }

  /** Whether we're in explicit preview mode */
  get isPreviewMode(): boolean {
    return this.mode === 'preview'
  }

  setCsrfToken(token: string) {
    this.csrfToken = token
  }

  /** Read CSRF token from cookie and set it on the client */
  syncCsrfTokenFromCookie() {
    if (typeof document !== 'undefined') {
      const cookies = document.cookie.split(';')
      for (const cookie of cookies) {
        const [name, value] = cookie.trim().split('=')
        if (name === 'pranaroute_csrf') {
          this.csrfToken = value
          break
        }
      }
    }
  }

  /** Read access token from cookie (if stored there) */
  syncAccessTokenFromCookie() {
    if (typeof document !== 'undefined') {
      const cookies = document.cookie.split(';')
      for (const cookie of cookies) {
        const [name, value] = cookie.trim().split('=')
        if (name === 'pranaroute_session') {
          this.accessToken = value
          break
        }
      }
    }
  }

  // ===== Preview mode fixture handlers (GET only) =====

  private async handlePreviewRequest(config: InternalAxiosRequestConfig) {
    const url = config.url || ''
    const method = config.method?.toLowerCase() || 'get'

    // Simulate network delay
    await new Promise((resolve) => setTimeout(resolve, 300))

    // Auth endpoints
    if (url === '/auth/login' && method === 'post') {
      return { data: { access_token: 'demo-token', token_type: 'bearer', expires_in: 28800, user: DEMO_USER, demo_mode: true } }
    }
    if (url === '/auth/me' && method === 'get') {
      return { data: DEMO_USER }
    }

    // Incident endpoints
    if (url === '/incidents' && method === 'get') {
      return { data: DEMO_INCIDENTS }
    }
    if (url.match(/^\/incidents\/[^/]+$/) && method === 'get') {
      const id = url.split('/')[2]
      const incident = DEMO_INCIDENTS.find((i) => i.id === id)
      if (incident) return { data: incident }
      throw new Error('Not found')
    }
    if (url.match(/^\/incidents\/[^/]+\/rank$/) && method === 'post') {
      const rankResponse: RankResponse = {
        rank_snapshot_id: `snapshot-${Date.now()}`,
        incident_id: url.split('/')[2],
        destination_revision: 0,
        ranked: DEMO_RANKED,
        excluded: DEMO_EXCLUDED,
        computed_at: new Date().toISOString(),
      }
      return { data: rankResponse }
    }

    // Hospital endpoints
    if (url === '/hospitals' && method === 'get') {
      return { data: DEMO_HOSPITALS }
    }
    if (url.match(/^\/hospitals\/[^/]+$/) && method === 'get') {
      const id = url.split('/')[2]
      const hospital = DEMO_HOSPITALS.find((h) => h.id === id)
      if (hospital) return { data: hospital }
      throw new Error('Not found')
    }

    // Events
    if (url.match(/^\/incidents\/[^/]+\/events$/) && method === 'get') {
      return { data: { events: [], next_sequence: null } }
    }

    // Default: return empty success for preview
    return { data: { preview_mode: true } }
  }

  // ===== Auth =====

  async login(login: string, password: string) {
    if (this.mode === 'preview') {
      return { access_token: 'demo-token', token_type: 'bearer', expires_in: 28800, user: DEMO_USER, demo_mode: true }
    }
    const response = await this.client.post('/auth/login', { login, password })
    const data = response.data
    if (data.access_token) {
      this.accessToken = data.access_token
    }
    // Sync CSRF token from cookie after login
    this.syncCsrfTokenFromCookie()
    return data
  }

  async logout() {
    if (this.mode === 'preview') return { message: 'Logged out' }
    const response = await this.client.post('/auth/logout')
    this.accessToken = null
    return response.data
  }

  async getMe() {
    if (this.mode === 'preview') return DEMO_USER
    const response = await this.client.get('/auth/me')
    return response.data
  }

  // ===== Incidents =====

  async createIncident(data: any) {
    if (this.mode === 'preview') {
      const newIncident: Incident = {
        ...DEMO_INCIDENTS[0],
        id: `incident-${Date.now()}`,
        crew_id: data.crew_id,
        location_ref: data.location_ref,
        created_at: new Date().toISOString(),
        state: 'CREATED',
        destination_facility_id: null,
        destination_revision: 0,
        state_version: 1,
        fmc_at: data.fmc_at || null,
        simulated: true,
        arrived_at: null,
        handed_over_at: null,
        cancelled_at: null,
      }
      return newIncident
    }
    const response = await this.client.post('/incidents', data)
    return response.data
  }

  async listIncidents(params?: { state?: string }) {
    if (this.mode === 'preview') {
      let incidents = DEMO_INCIDENTS
      if (params?.state) {
        incidents = incidents.filter((i) => i.state === params.state)
      }
      return incidents
    }
    const response = await this.client.get('/incidents', { params })
    return response.data
  }

  async getIncident(id: string) {
    if (this.mode === 'preview') {
      const incident = DEMO_INCIDENTS.find((i) => i.id === id)
      if (incident) return incident
      throw new Error('Not found')
    }
    const response = await this.client.get(`/incidents/${id}`)
    return response.data
  }

  async confirmIntake(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id }
    const response = await this.client.post(`/incidents/${id}/intake`, data)
    return response.data
  }

  async markEnRoute(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id, state: 'EN_ROUTE' }
    const response = await this.client.post(`/incidents/${id}/en-route`, data)
    return response.data
  }

  async confirmDestination(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id, destination_facility_id: data.facility_id }
    const response = await this.client.post(`/incidents/${id}/destination`, data)
    return response.data
  }

  async submitVitals(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id }
    const response = await this.client.post(`/incidents/${id}/vitals`, data)
    return response.data
  }

  async markArrived(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id, state: 'ARRIVED' }
    const response = await this.client.post(`/incidents/${id}/arrive`, data)
    return response.data
  }

  async handover(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id, state: 'HANDED_OVER' }
    const response = await this.client.post(`/incidents/${id}/handover`, data)
    return response.data
  }

  async cancelIncident(id: string, data: any) {
    if (this.mode === 'preview') return { ...DEMO_INCIDENTS[0], id, state: 'CANCELLED' }
    const response = await this.client.post(`/incidents/${id}/cancel`, data)
    return response.data
  }

  // ===== Ranking =====

  async rankHospitals(id: string, data: any): Promise<RankResponse> {
    if (this.mode === 'preview') {
      return {
        rank_snapshot_id: `snapshot-${Date.now()}`,
        incident_id: id,
        destination_revision: 0,
        ranked: DEMO_RANKED,
        excluded: DEMO_EXCLUDED,
        computed_at: new Date().toISOString(),
      }
    }
    const response = await this.client.post(`/incidents/${id}/rank`, data)
    return response.data
  }

  // ===== Requests =====

  async createRequest(incidentId: string, data: any) {
    if (this.mode === 'preview') return { id: `request-${Date.now()}`, incident_id: incidentId, ...data, state: 'PENDING' }
    const response = await this.client.post(`/incidents/${incidentId}/requests`, data)
    return response.data
  }

  async acceptRequest(requestId: string, data: any) {
    if (this.mode === 'preview') return { request_id: requestId, state: 'ACCEPTED_HELD' }
    const response = await this.client.post(`/requests/${requestId}/accept`, data)
    return response.data
  }

  async rejectRequest(requestId: string, data: any) {
    if (this.mode === 'preview') return { id: requestId, state: 'REJECTED' }
    const response = await this.client.post(`/requests/${requestId}/reject`, data)
    return response.data
  }

  // ===== Holds =====

  async renewHold(holdId: string, data: any) {
    if (this.mode === 'preview') return { id: holdId, state: 'ACTIVE' }
    const response = await this.client.post(`/holds/${holdId}/renew`, data)
    return response.data
  }

  async releaseHold(holdId: string, data: any) {
    if (this.mode === 'preview') return { id: holdId, state: 'RELEASED' }
    const response = await this.client.post(`/holds/${holdId}/release`, data)
    return response.data
  }

  // ===== Hospitals =====

  async listHospitals() {
    if (this.mode === 'preview') return DEMO_HOSPITALS
    const response = await this.client.get('/hospitals')
    return response.data
  }

  async getHospital(id: string) {
    if (this.mode === 'preview') {
      const hospital = DEMO_HOSPITALS.find((h) => h.id === id)
      if (hospital) return hospital
      throw new Error('Not found')
    }
    const response = await this.client.get(`/hospitals/${id}`)
    return response.data
  }

  async submitReadiness(facilityId: string, data: any) {
    if (this.mode === 'preview') return { id: `report-${Date.now()}`, disposition: 'ACCEPTED', message: 'Readiness report accepted' }
    const response = await this.client.post(`/hospitals/${facilityId}/readiness`, data)
    return response.data
  }

  async listHospitalRequests(facilityId: string, state?: string) {
    if (this.mode === 'preview') return []
    const response = await this.client.get(`/hospitals/${facilityId}/requests`, { params: { state } })
    return response.data
  }

  // ===== Events =====

  async getEvents(incidentId: string, after: number = 0, limit: number = 100): Promise<EventsListResponse> {
    if (this.mode === 'preview') return { events: [], next_sequence: null }
    const response = await this.client.get(`/incidents/${incidentId}/events`, { params: { after, limit } })
    return response.data
  }

  // ===== Snapshot / Recovery (T11) =====

  /**
   * Get authoritative incident snapshot for recovery after disconnect.
   * Returns the full incident state with current event sequence watermark.
   */
  async getSnapshot(incidentId: string): Promise<{
    incident: Incident
    events: IncidentEvent[]
    next_sequence: number
    snapshot_at: string
  }> {
    if (this.mode === 'preview') {
      return {
        incident: DEMO_INCIDENTS[0],
        events: [],
        next_sequence: 1,
        snapshot_at: new Date().toISOString(),
      }
    }
    const response = await this.client.get(`/incidents/${incidentId}/snapshot`)
    return response.data
  }

  // ===== Simulation =====

  async resetSimulation(scenario: string = 'default') {
    if (this.mode === 'preview') return { message: 'Simulation reset', scenario }
    const response = await this.client.post('/simulation/reset', { fixture_scenario: scenario, confirm: true })
    return response.data
  }
}

// Singleton instance for app-wide use
export const api = new ApiClient()

// ===== WebSocket Manager =====

export class WebSocketManager {
  private ws: WebSocket | null = null
  private incidentId: string | null = null
  private handlers: Map<string, (data: any) => void> = new Map()
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5
  private reconnectDelay = 1000
  private mode: ConnectionMode

  constructor(mode: ConnectionMode = getInitialMode()) {
    this.mode = mode
  }

  setMode(mode: ConnectionMode) {
    this.mode = mode
  }

  connect(incidentId: string, onMessage: (data: any) => void) {
    this.incidentId = incidentId
    this.handlers.set('message', onMessage)

    if (this.mode === 'preview') {
      console.log('[Preview Mode] Simulated WebSocket connected for incident', incidentId)
      this.handlers.get('message')?.({
        type: 'preview.connected',
        incident_id: incidentId,
        message: 'Preview mode WebSocket connected',
      })
      return
    }

    const wsUrl = `${WS_BASE_URL}/ws/incidents/${incidentId}`
    this.ws = new WebSocket(wsUrl)

    this.ws.onopen = () => {
      console.log('WebSocket connected')
      this.reconnectAttempts = 0
    }

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        this.handlers.get('message')?.(data)
      } catch (e) {
        console.error('Failed to parse WebSocket message', e)
      }
    }

    this.ws.onclose = () => {
      console.log('WebSocket disconnected')
      this.attemptReconnect(onMessage)
    }

    this.ws.onerror = (error) => {
      console.error('WebSocket error', error)
    }
  }

  private attemptReconnect(onMessage: (data: any) => void) {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.log('Max reconnect attempts reached')
      return
    }
    this.reconnectAttempts++
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1)
    console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`)
    setTimeout(() => {
      if (this.incidentId) {
        this.connect(this.incidentId, onMessage)
      }
    }, delay)
  }

  disconnect() {
    if (this.ws) {
      this.ws.close()
      this.ws = null
    }
    this.incidentId = null
    this.handlers.clear()
  }

  send(data: any) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    }
  }
}

export const wsManager = new WebSocketManager()