import axios, { AxiosInstance, AxiosError, InternalAxiosRequestConfig } from 'axios'
import { DEMO_MODE, DEMO_INCIDENTS, DEMO_HOSPITALS, DEMO_RANKED, DEMO_EXCLUDED, DEMO_USER } from '@/data/fixtures'
import { Incident, Hospital, RankResponse, RankedFacility, ExcludedFacility, User, LoginResponse } from '@/api/types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000'

// Check if we should use demo (fixture-only) mode
const USE_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true' || DEMO_MODE

class ApiClient {
  private client: AxiosInstance
  private csrfToken: string | null = null
  private demoMode: boolean

  constructor() {
    this.demoMode = USE_DEMO_MODE
    this.client = axios.create({
      baseURL: API_BASE_URL,
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
      },
    })

    // Request interceptor for idempotency key and CSRF
    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      if (['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['Idempotency-Key'] = crypto.randomUUID()
      }
      if (this.csrfToken && ['post', 'put', 'patch', 'delete'].includes(config.method || '')) {
        config.headers['X-CSRF-Token'] = this.csrfToken
      }
      return config
    })

    // Response interceptor - in demo mode, simulate API responses
    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        // In demo mode, fall back to fixtures for all API calls
        if (this.demoMode) {
          console.warn('[Demo Mode] API unavailable, using fixtures:', error.message)
          return this.handleDemoRequest(error.config as InternalAxiosRequestConfig)
        }
        return Promise.reject(error)
      }
    )
  }

  private async handleDemoRequest(config: InternalAxiosRequestConfig) {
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
    if (url === '/incidents' && method === 'post') {
      const newIncident: Incident = {
        ...DEMO_INCIDENTS[0],
        id: `incident-${Date.now()}`,
        created_at: new Date().toISOString(),
      }
      return { data: newIncident }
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

    // Default: return empty success
    return { data: { demo_mode: true } }
  }

  setCsrfToken(token: string) {
    this.csrfToken = token
  }

  get isDemoMode() {
    return this.demoMode
  }

  // Auth
  async login(login: string, password: string) {
    if (this.demoMode) {
      return { data: { access_token: 'demo-token', token_type: 'bearer', expires_in: 28800, user: DEMO_USER, demo_mode: true } }
    }
    const response = await this.client.post('/auth/login', { login, password })
    return response
  }

  async logout() {
    if (this.demoMode) return { data: { message: 'Logged out' } }
    const response = await this.client.post('/auth/logout')
    return response
  }

  async getMe() {
    if (this.demoMode) return { data: DEMO_USER }
    const response = await this.client.get('/auth/me')
    return response
  }

  // Incidents
  async createIncident(data: any) {
    if (this.demoMode) {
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
      return { data: newIncident }
    }
    const response = await this.client.post('/incidents', data)
    return response
  }

  async listIncidents(params?: { state?: string }) {
    if (this.demoMode) {
      let incidents = DEMO_INCIDENTS
      if (params?.state) {
        incidents = incidents.filter((i) => i.state === params.state)
      }
      return { data: incidents }
    }
    const response = await this.client.get('/incidents', { params })
    return response
  }

  async getIncident(id: string) {
    if (this.demoMode) {
      const incident = DEMO_INCIDENTS.find((i) => i.id === id)
      if (incident) return { data: incident }
      throw new Error('Not found')
    }
    const response = await this.client.get(`/incidents/${id}`)
    return response
  }

  async confirmIntake(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id } }
    const response = await this.client.post(`/incidents/${id}/intake`, data)
    return response
  }

  async markEnRoute(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id, state: 'EN_ROUTE' } }
    const response = await this.client.post(`/incidents/${id}/en-route`, data)
    return response
  }

  async confirmDestination(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id, destination_facility_id: data.facility_id } }
    const response = await this.client.post(`/incidents/${id}/destination`, data)
    return response
  }

  async submitVitals(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id } }
    const response = await this.client.post(`/incidents/${id}/vitals`, data)
    return response
  }

  async markArrived(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id, state: 'ARRIVED' } }
    const response = await this.client.post(`/incidents/${id}/arrive`, data)
    return response
  }

  async handover(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id, state: 'HANDED_OVER' } }
    const response = await this.client.post(`/incidents/${id}/handover`, data)
    return response
  }

  async cancelIncident(id: string, data: any) {
    if (this.demoMode) return { data: { ...DEMO_INCIDENTS[0], id, state: 'CANCELLED' } }
    const response = await this.client.post(`/incidents/${id}/cancel`, data)
    return response
  }

  // Ranking
  async rankHospitals(id: string, data: any) {
    if (this.demoMode) {
      const rankResponse: RankResponse = {
        rank_snapshot_id: `snapshot-${Date.now()}`,
        incident_id: id,
        destination_revision: 0,
        ranked: DEMO_RANKED,
        excluded: DEMO_EXCLUDED,
        computed_at: new Date().toISOString(),
      }
      return { data: rankResponse }
    }
    const response = await this.client.post(`/incidents/${id}/rank`, data)
    return response
  }

  // Requests
  async createRequest(incidentId: string, data: any) {
    if (this.demoMode) return { data: { id: `request-${Date.now()}`, incident_id: incidentId, ...data, state: 'PENDING' } }
    const response = await this.client.post(`/incidents/${incidentId}/requests`, data)
    return response
  }

  async acceptRequest(requestId: string, data: any) {
    if (this.demoMode) return { data: { request_id: requestId, state: 'ACCEPTED_HELD' } }
    const response = await this.client.post(`/requests/${requestId}/accept`, data)
    return response
  }

  async rejectRequest(requestId: string, data: any) {
    if (this.demoMode) return { data: { id: requestId, state: 'REJECTED' } }
    const response = await this.client.post(`/requests/${requestId}/reject`, data)
    return response
  }

  // Holds
  async renewHold(holdId: string, data: any) {
    if (this.demoMode) return { data: { id: holdId, state: 'ACTIVE' } }
    const response = await this.client.post(`/holds/${holdId}/renew`, data)
    return response
  }

  async releaseHold(holdId: string, data: any) {
    if (this.demoMode) return { data: { id: holdId, state: 'RELEASED' } }
    const response = await this.client.post(`/holds/${holdId}/release`, data)
    return response
  }

  // Hospitals
  async listHospitals() {
    if (this.demoMode) return { data: DEMO_HOSPITALS }
    const response = await this.client.get('/hospitals')
    return response
  }

  async getHospital(id: string) {
    if (this.demoMode) {
      const hospital = DEMO_HOSPITALS.find((h) => h.id === id)
      if (hospital) return { data: hospital }
      throw new Error('Not found')
    }
    const response = await this.client.get(`/hospitals/${id}`)
    return response
  }

  async submitReadiness(facilityId: string, data: any) {
    if (this.demoMode) return { data: { id: `report-${Date.now()}`, disposition: 'ACCEPTED', message: 'Readiness report accepted' } }
    const response = await this.client.post(`/hospitals/${facilityId}/readiness`, data)
    return response
  }

  async listHospitalRequests(facilityId: string, state?: string) {
    if (this.demoMode) return { data: [] }
    const response = await this.client.get(`/hospitals/${facilityId}/requests`, { params: { state } })
    return response
  }

  // Events
  async getEvents(incidentId: string, after: number = 0, limit: number = 100) {
    if (this.demoMode) return { data: { events: [], next_sequence: null } }
    const response = await this.client.get(`/incidents/${incidentId}/events`, { params: { after, limit } })
    return response
  }

  // Simulation
  async resetSimulation(scenario: string = 'default') {
    if (this.demoMode) return { data: { message: 'Simulation reset', scenario } }
    const response = await this.client.post('/simulation/reset', { fixture_scenario: scenario, confirm: true })
    return response
  }
}

export const api = new ApiClient()

// WebSocket connection manager (demo mode uses simulated events)
export class WebSocketManager {
  private ws: WebSocket | null = null
  private incidentId: string | null = null
  private handlers: Map<string, (data: any) => void> = new Map()
  private demoMode: boolean

  constructor() {
    this.demoMode = USE_DEMO_MODE
  }

  connect(incidentId: string, onMessage: (data: any) => void) {
    this.incidentId = incidentId
    this.handlers.set('message', onMessage)

    if (this.demoMode) {
      // Simulate WebSocket events in demo mode
      console.log('[Demo Mode] Simulated WebSocket connected for incident', incidentId)
      this.handlers.get('message')?.({
        type: 'demo.connected',
        incident_id: incidentId,
        message: 'Demo mode WebSocket connected',
      })
      return
    }

    const wsUrl = `${WS_BASE_URL}/ws/incidents/${incidentId}`
    this.ws = new WebSocket(wsUrl)

    this.ws.onopen = () => {
      console.log('WebSocket connected')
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
    }

    this.ws.onerror = (error) => {
      console.error('WebSocket error', error)
    }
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