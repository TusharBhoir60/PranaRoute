import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios'
import { DEMO_INCIDENTS, DEMO_HOSPITALS, DEMO_RANKED, DEMO_EXCLUDED, DEMO_USER } from '@/data/fixtures'
import type {
  CrewSummary, DemoOptionsResponse, DemoSessionRequest, ErrorResponse, EventsListResponse, Hospital,
  HospitalRequestListItem, Incident, IncidentSnapshot, PreAlert, RankResponse, Request, RequestAcceptRequest,
  RequestRejectRequest, User,
} from '@/api/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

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
  const modeOverride = typeof window !== 'undefined' && import.meta.env.VITE_SHOW_MODE_TOGGLE === 'true'
    ? window.sessionStorage.getItem('pranaroute-mode') : null
  if (modeOverride === 'preview' || modeOverride === 'backend') return modeOverride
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
    const data = error.response?.data as Partial<ErrorResponse> & { detail?: unknown } | undefined
    const fallback = typeof data?.detail === 'string' ? data.detail : error.message
    return new ApiError(data?.error?.message ?? fallback, status, data?.error?.code ?? null, data?.error?.details)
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
export type IncidentTransport = 'idle' | 'connecting' | 'live' | 'polling' | 'disconnected'

export interface ConnectionState {
  mode: ConnectionMode
  connected: boolean
  lastSync: Date | null
  stale: boolean
  error: ApiError | null
  incidentTransport: IncidentTransport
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
  private mode: ConnectionMode
  private connectionState: ConnectionState
  private unauthorizedListeners = new Set<() => void>()
  private stateListeners: Set<(state: ConnectionState) => void> = new Set()

  constructor(initialMode?: ConnectionMode) {
    this.mode = initialMode ?? getInitialMode()
    this.connectionState = {
      mode: this.mode,
      connected: false,
      lastSync: null,
      stale: false,
      error: null,
      incidentTransport: 'idle',
    }

    this.client = axios.create({
      baseURL: API_BASE_URL,
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 10000,
    })

    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      if (['post', 'put', 'patch', 'delete'].includes(config.method ?? '')) {
        if (!config.headers.has('Idempotency-Key')) {
          config.headers.set('Idempotency-Key', crypto.randomUUID())
        }
        const csrf = document.cookie.split('; ').find((cookie) => cookie.startsWith('pranaroute_csrf='))
        if (csrf) config.headers.set('X-CSRF-Token', csrf.slice('pranaroute_csrf='.length))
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
        if (axios.isCancel(error)) return Promise.reject(error)
        if (error.response?.status === 401 && !['/auth/login', '/auth/me'].includes(error.config?.url ?? '')) {
          this.unauthorizedListeners.forEach((listener) => listener())
        }
        const apiError = ApiError.fromAxiosError(error)
        const unreachable = apiError.isNetworkError || (apiError.status ?? 0) >= 500
        this.updateConnectionState({
          connected: !unreachable,
          stale: unreachable,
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

  onUnauthorized(listener: () => void): () => void {
    this.unauthorizedListeners.add(listener)
    return () => this.unauthorizedListeners.delete(listener)
  }

  /** Get current connection state */
  getConnectionState(): ConnectionState {
    return { ...this.connectionState }
  }

  setIncidentTransport(incidentTransport: IncidentTransport) {
    this.updateConnectionState({ incidentTransport })
  }

  /** Switch connection mode in a fresh application session. */
  setMode(mode: ConnectionMode) {
    if (import.meta.env.VITE_SHOW_MODE_TOGGLE !== 'true') return
    window.sessionStorage.setItem('pranaroute-mode', mode)
    window.location.reload()
  }

  get currentMode(): ConnectionMode {
    return this.mode
  }

  get isPreviewMode(): boolean {
    return this.mode === 'preview'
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

  async getDemoOptions(signal?: AbortSignal): Promise<DemoOptionsResponse> {
    if (this.mode === 'preview') {
      return {
        enabled: true,
        roles: ['CREW', 'DISPATCH', 'HOSPITAL'],
        facilities: DEMO_HOSPITALS.map((h) => ({ fixture_key: h.fixture_key, display_name: h.display_name })),
        crews: ['Ambulance 101', 'Ambulance 102'],
        workspace_ttl_seconds: 7200,
      }
    }
    const response = await this.client.get<DemoOptionsResponse>('/auth/demo/options', { signal })
    return response.data
  }

  async startDemoSession(payload: DemoSessionRequest): Promise<{ user: User }> {
    if (this.mode === 'preview') return { user: await this.getMe() }
    const response = await this.client.post('/auth/demo', payload, {
      headers: { 'X-Session-Mode': 'cookie' },
    })
    return response.data
  }

  async login(login: string, password: string): Promise<{ user: User }> {
    if (this.mode === 'preview') return { user: await this.getMe() }
    const response = await this.client.post('/auth/login', { login, password }, {
      headers: { 'X-Session-Mode': 'cookie' },
    })
    return response.data
  }

  async logout() {
    if (this.mode === 'preview') return
    await this.client.post('/auth/logout')
  }

  async getMe(signal?: AbortSignal): Promise<User> {
    if (this.mode === 'preview') return { ...DEMO_USER, crew_id: DEMO_INCIDENTS[0].crew_id, crew_label: 'Ambulance 101' }
    const response = await this.client.get('/auth/me', { signal })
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

  async listCrews(): Promise<CrewSummary[]> {
    this.requireBackend()
    return (await this.client.get<CrewSummary[]>('/incidents/crews')).data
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
    const response = await this.client.post(`/incidents/requests/${requestId}/accept`, data)
    return response.data
  }

  async rejectRequest(requestId: string, data: any) {
    if (this.mode === 'preview') return { id: requestId, state: 'REJECTED' }
    const response = await this.client.post(`/incidents/requests/${requestId}/reject`, data)
    return response.data
  }

  async divertIncident(incidentId: string, data: {
    facility_id: string
    expected_state_version: number
    expected_destination_revision: number
    reason: string
  }) {
    this.requireBackend()
    return (await this.client.post<Incident>(`/incidents/${incidentId}/diversion`, data)).data
  }

  async acceptAlternate(requestId: string, data: RequestAcceptRequest) {
    this.requireBackend()
    return (await this.client.post(`/incidents/requests/${requestId}/accept-alternate`, data)).data
  }

  async acceptAlternateHospital(requestId: string, data: RequestAcceptRequest) {
    this.requireBackend()
    return (await this.client.post<Request>(`/incidents/requests/${requestId}/accept-alternate-hospital`, data)).data
  }

  async rejectAlternateHospital(requestId: string, data: RequestRejectRequest) {
    this.requireBackend()
    return (await this.client.post<Request>(`/incidents/requests/${requestId}/reject-alternate-hospital`, data)).data
  }

  private requireBackend() {
    if (this.mode === 'preview') throw new ApiError('Connect to the backend to perform this action.', null, null)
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

  async listHospitals(): Promise<Hospital[]> {
    if (this.mode === 'preview') return DEMO_HOSPITALS
    const response = await this.client.get('/hospitals')
    return response.data
  }

  async getHospital(id: string): Promise<Hospital> {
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

  async listHospitalRequests(facilityId: string, state?: string): Promise<HospitalRequestListItem[]> {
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
  async getSnapshot(incidentId: string, signal?: AbortSignal): Promise<IncidentSnapshot> {
    if (this.mode === 'preview') {
      const incident = DEMO_INCIDENTS.find((item) => item.id === incidentId)
      if (!incident) throw new ApiError('Incident not found', 404, 'NOT_FOUND')
      return {
        incident,
        events: [],
        next_sequence: 1,
        snapshot_at: new Date().toISOString(),
        active_hold: null,
        requests: [],
        latest_rank: null,
      }
    }
    return (await this.client.get<IncidentSnapshot>(`/incidents/${incidentId}/snapshot`, { signal })).data
  }

  async getPreAlert(incidentId: string) {
    this.requireBackend()
    return (await this.client.get<PreAlert>(`/incidents/${incidentId}/pre-alert`)).data
  }

  async getDemoEvidence() {
    this.requireBackend()
    return (await this.client.get<{
      demo_mode: boolean
      facility_count: number
      event_counts: { event_type: string; count: number }[]
      audit_count: number
      scenarios: { id: string; name: string; description: string }[]
    }>('/simulation/evidence')).data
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
